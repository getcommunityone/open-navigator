"""
OAuth authentication routes - HuggingFace, Google, Facebook, GitHub
"""
import hashlib
import hmac
import os
from datetime import UTC, datetime, timedelta
from typing import Annotated, Any
from urllib.parse import urlencode

import httpx
from dotenv import load_dotenv
from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.responses import RedirectResponse
from loguru import logger
from pydantic import BaseModel
from sqlalchemy import func
from sqlalchemy.orm import Session

from api.auth import create_access_token, generate_state_token, is_admin_email
from api.database import get_db
from api.error_pages import SUPPORT_EMAIL
from api.models import OAuthState, User
from api.origins import is_safe_redirect

# Load environment variables from .env file
load_dotenv()

router = APIRouter(prefix="/auth", tags=["authentication"])
DbSession = Annotated[Session, Depends(get_db)]


def _utcnow_naive() -> datetime:
    """UTC timestamp without tzinfo to match naive SQLAlchemy DateTime columns."""
    return datetime.now(UTC).replace(tzinfo=None)


def _is_expired(expires_at: datetime) -> bool:
    """Compare an OAuthState.expires_at (naive or aware UTC) against current UTC."""
    now = datetime.now(UTC)
    if expires_at.tzinfo is None:
        return expires_at < now.replace(tzinfo=None)
    return expires_at < now

# OAuth provider configurations
OAUTH_PROVIDERS = {
    'huggingface': {
        'authorize_url': 'https://huggingface.co/oauth/authorize',
        'token_url': 'https://huggingface.co/oauth/token',
        'userinfo_url': 'https://huggingface.co/api/whoami-v2',
        'scope': 'openid profile email',
        'client_id_env': 'HUGGINGFACE_CLIENT_ID',
        'client_secret_env': 'HUGGINGFACE_CLIENT_SECRET',
    },
    'google': {
        'authorize_url': 'https://accounts.google.com/o/oauth2/v2/auth',
        'token_url': 'https://oauth2.googleapis.com/token',
        'userinfo_url': 'https://www.googleapis.com/oauth2/v2/userinfo',
        'scope': 'openid email profile',
        'client_id_env': 'GOOGLE_CLIENT_ID',
        'client_secret_env': 'GOOGLE_CLIENT_SECRET',
    },
    'facebook': {
        'authorize_url': 'https://www.facebook.com/v18.0/dialog/oauth',
        'token_url': 'https://graph.facebook.com/v18.0/oauth/access_token',
        'userinfo_url': 'https://graph.facebook.com/me?fields=id,name,email,picture',
        'scope': 'email public_profile',
        'client_id_env': 'FACEBOOK_APP_ID',
        'client_secret_env': 'FACEBOOK_APP_SECRET',
    },
    'github': {
        'authorize_url': 'https://github.com/login/oauth/authorize',
        'token_url': 'https://github.com/login/oauth/access_token',
        'userinfo_url': 'https://api.github.com/user',
        'scope': 'user:email',
        'client_id_env': 'GITHUB_CLIENT_ID',
        'client_secret_env': 'GITHUB_CLIENT_SECRET',
    },
}


# Response models
class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: dict


class UserResponse(BaseModel):
    user_id: int
    email: str
    username: str | None
    full_name: str | None
    avatar_url: str | None
    oauth_provider: str | None
    state: str | None
    county: str | None
    city: str | None
    school_board: str | None
    profile_completed: bool | None
    is_admin: bool | None = False


# Helper functions
def get_base_url(request: Request) -> str:
    """
    Get the base URL from the request, handling proxy headers
    
    In production (HuggingFace Spaces with nginx reverse proxy):
    - Returns: https://www.communityone.com
    
    In local development:
    - Returns: http://localhost:8001
    """
    # Check for explicit API_BASE_URL override first
    if (base_url := os.getenv('API_BASE_URL')) and 'localhost' not in base_url and '127.0.0.1' not in base_url:
        # Only use if it's not the default localhost value
        return base_url
    
    # Detect from request headers (handles nginx reverse proxy)
    scheme = request.headers.get('x-forwarded-proto', request.url.scheme)
    host = request.headers.get('x-forwarded-host', request.headers.get('host', request.url.netloc))
    
    # Clean up host (remove port if it's standard)
    if ':' in host:
        host_parts = host.split(':')
        port = host_parts[1]
        # Remove standard ports
        if (scheme == 'https' and port == '443') or (scheme == 'http' and port == '80'):
            host = host_parts[0]
    
    return f"{scheme}://{host}"


def get_or_create_user(
    db: Session,
    email: str,
    provider: str,
    oauth_id: str,
    full_name: str | None = None,
    avatar_url: str | None = None,
    username: str | None = None,
    email_verified: bool = False,
) -> User:
    """Get existing user or create new one from OAuth data"""
    
    # Try to find existing user by OAuth ID first
    user = db.query(User).filter(
        User.oauth_provider == provider,
        User.oauth_id == oauth_id
    ).first()
    
    # Admin status is derived from the ADMIN_EMAILS allowlist and re-evaluated on
    # every login, so promoting/demoting an admin is a config change, not a DB edit.
    admin = is_admin_email(email)

    if user:
        # Update user info if changed. Keep email in sync with the provider: it
        # is the identity `is_admin`/`require_admin` key off, so letting it drift
        # would silently lock out an admin whose provider email changed.
        user.email = email
        user.full_name = full_name or user.full_name
        user.avatar_url = avatar_url or user.avatar_url
        user.username = username or user.username
        user.last_login = _utcnow_naive()
        user.is_admin = admin
        db.commit()
        user.created_this_sign_in = False
        return user

    # Try to find by email
    # Case-insensitive: an email-only newsletter sign-up (#4251) stores the address in lower case.
    user = db.query(User).filter(func.lower(User.email) == (email or '').lower()).first()

    if user:
        # Merging a new OAuth identity into a pre-existing account (matched only
        # by email, not by this provider's own oauth_id) is an account-takeover
        # vector unless the provider attests the email is verified. Refuse
        # otherwise — email is unique, so a separate account isn't possible.
        if not email_verified:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=(
                    "An account with this email already exists. Sign in with the "
                    "method you used originally, then link this provider from "
                    "settings."
                ),
            )
        # Link OAuth account to existing user
        user.oauth_provider = provider
        user.oauth_id = oauth_id
        user.full_name = full_name or user.full_name
        user.avatar_url = avatar_url or user.avatar_url
        user.username = username or user.username
        user.last_login = _utcnow_naive()
        user.is_verified = True  # OAuth emails are verified
        user.is_admin = admin
        db.commit()
        user.created_this_sign_in = False
        return user

    # Create new user
    user = User(
        email=email,
        username=username,
        full_name=full_name,
        avatar_url=avatar_url,
        oauth_provider=provider,
        oauth_id=oauth_id,
        is_verified=True,
        is_active=True,
        is_admin=admin,
        last_login=_utcnow_naive(),
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    # #2595: not stored; tells the callback this sign-in created the account (GA4 sign_up, not login).
    user.created_this_sign_in = True
    return user


def auth_redirect_params(jwt_token: str, user: Any, provider: str) -> dict[str, str]:
    """The query the callback adds to its redirect (#2595): the token, and whether this sign-in created the account
    (`auth=sign_up`) or signed in an existing one (`auth=login`), with the provider as `auth_method`. The app sends the GA4
    event of that name with `method` and strips all three from the address bar. No email, name or id goes in."""
    return {
        'token': jwt_token,
        'auth': 'sign_up' if getattr(user, 'created_this_sign_in', False) else 'login',
        'auth_method': provider,
    }


# OAuth routes
class SignInProviders(BaseModel):
    """The sign-in methods this site can start (#4086): those whose client id and secret are both set here."""

    providers: list[str]


# The order the sign-in screens list them in.
PROVIDER_ORDER = ("google", "facebook", "github", "huggingface")


def configured_providers(env: Any = None) -> list[str]:
    """The providers with both settings non-empty, in ``PROVIDER_ORDER``. Names only: no setting's value leaves here."""
    env = os.environ if env is None else env
    out = []
    for name in PROVIDER_ORDER:
        config = OAUTH_PROVIDERS[name]
        if (env.get(config["client_id_env"]) or "").strip() and (env.get(config["client_secret_env"]) or "").strip():
            out.append(name)
    return out


@router.get("/providers", response_model=SignInProviders)
def sign_in_providers() -> SignInProviders:
    """#4086: which sign-in buttons to offer. A provider not set up on this site would only answer 503, so it is left out."""
    return SignInProviders(providers=configured_providers())


@router.get("/login/{provider}")
async def oauth_login(
    provider: str,
    request: Request,
    db: DbSession,
    redirect_uri: str | None = None
):
    """
    Initiate OAuth login flow
    
    Supported providers: huggingface, google, facebook, github
    """
    if provider not in OAUTH_PROVIDERS:
        raise HTTPException(status_code=400, detail=f"Unsupported provider: {provider}")

    # The callback appends the freshly minted JWT to redirect_uri, so an
    # attacker-controlled target would exfiltrate the token. Drop anything not
    # provably safe (an allowlisted origin or a same-origin relative path) and
    # fall back to the trusted default — never hard-fail login over it.
    if redirect_uri and not is_safe_redirect(redirect_uri):
        logger.warning("Dropping unsafe OAuth redirect_uri: {}", redirect_uri)
        redirect_uri = None

    config = OAUTH_PROVIDERS[provider]
    client_id = os.getenv(config['client_id_env'])
    client_secret = os.getenv(config['client_secret_env'])

    # Missing OAuth credentials is a configuration problem, not a server crash.
    # Return a clear 503 so the cause is visible instead of a swallowed 500.
    if not client_id or not client_secret:
        missing = config['client_id_env'] if not client_id else config['client_secret_env']
        logger.error("OAuth not configured for {}: missing env var {}", provider, missing)
        raise HTTPException(
            status_code=503,
            detail=(
                f"{provider.title()} sign-in is temporarily unavailable "
                f"(server is missing {missing}). Please try another sign-in method "
                f"or contact {SUPPORT_EMAIL}."
            ),
        )

    # Generate state token for CSRF protection and persist it.
    # A failure here is almost always a missing/unmigrated oauth_states table —
    # surface that explicitly rather than letting it fall through as a generic 500.
    state = generate_state_token()
    try:
        oauth_state = OAuthState(
            state_token=state,
            provider=provider,
            redirect_uri=redirect_uri,
            expires_at=_utcnow_naive() + timedelta(minutes=10),
        )
        db.add(oauth_state)
        db.commit()
    except Exception as e:  # noqa: BLE001 - convert any DB error into a clean 503
        db.rollback()
        logger.exception("Failed to persist OAuth state for {}: {}", provider, e)
        raise HTTPException(
            status_code=503,
            detail=(
                f"{provider.title()} sign-in is temporarily unavailable "
                "(could not start the login session). Please try again shortly "
                f"or contact {SUPPORT_EMAIL}."
            ),
        )
    
    # Build callback URL dynamically from request (handles both local and production)
    base_url = get_base_url(request)
    callback_url = f"{base_url}/api/auth/callback/{provider}"
    
    # Build authorization URL
    params = {
        'client_id': client_id,
        'redirect_uri': callback_url,
        'scope': config['scope'],
        'state': state,
        'response_type': 'code',
    }
    
    auth_url = f"{config['authorize_url']}?{urlencode(params)}"
    return RedirectResponse(url=auth_url)


def _with_query(url: str, params: str) -> str:
    """Append encoded ``params`` to ``url``, keeping a query it already has (``/?state=GA``)."""
    base, separator, fragment = url.partition("#")
    return f"{base}{'&' if '?' in base else '?'}{params}{separator}{fragment}"


def _safe_error_redirect_base(oauth_state) -> str:
    """Base URL for an OAuth *error* redirect, re-validated against the allowlist.

    ``redirect_uri`` is validated at ``/login`` before it is stored, but a stale
    ``OAuthState`` row (one written before a deploy, or by any future code path
    that skips that check) could still carry an unsafe target. An error redirect
    echoes attacker-controllable text in the query string, so never bounce it to
    anything not provably safe — fall back to a same-origin ``/``.
    """
    frontend_url = os.getenv('FRONTEND_URL', '')
    redirect_url = oauth_state.redirect_uri or (
        frontend_url if frontend_url and 'localhost' not in frontend_url else '/'
    )
    return redirect_url if is_safe_redirect(redirect_url) else '/'


@router.get("/callback/{provider}", name="oauth_callback")
async def oauth_callback(
    provider: str,
    request: Request,
    db: DbSession,
    code: str | None = None,
    state: str | None = None,
    error: str | None = None,
):
    """OAuth callback handler"""
    
    if error:
        raise HTTPException(status_code=400, detail=f"OAuth error: {error}")
    
    if not code or not state:
        raise HTTPException(status_code=400, detail="Missing code or state parameter")
    
    if provider not in OAUTH_PROVIDERS:
        raise HTTPException(status_code=400, detail=f"Unsupported provider: {provider}")
    
    # Verify state token
    oauth_state = db.query(OAuthState).filter(
        OAuthState.state_token == state,
        OAuthState.provider == provider
    ).first()
    
    if not oauth_state or _is_expired(oauth_state.expires_at):
        # Phones often load the callback twice (Android Google handoff, Back after
        # signing in, a restored tab): the state row is deleted on first use, so the
        # second load lands here. Never log the user in (CSRF), but send them back
        # with a retry message instead of a dead-end 400 page (#1577).
        reason = "missing" if not oauth_state else "expired"
        logger.warning("OAuth callback for {} rejected: state {}", provider, reason)
        redirect_url = _safe_error_redirect_base(oauth_state) if oauth_state else '/'
        if oauth_state:
            db.delete(oauth_state)
            db.commit()
        params = urlencode({'error': "Your sign-in timed out or was already used. Please sign in again."})
        return RedirectResponse(url=_with_query(redirect_url, params), status_code=302)
    
    config = OAUTH_PROVIDERS[provider]
    client_id = os.getenv(config['client_id_env'])
    client_secret = os.getenv(config['client_secret_env'])
    
    # Build callback URL dynamically from request (must match the one sent to authorize)
    base_url = get_base_url(request)
    callback_url = f"{base_url}/api/auth/callback/{provider}"
    
    # Exchange code for access token
    try:
        logger.info(f"🔐 [{provider.upper()}] Starting token exchange")
        logger.info(
            f"🔐 [{provider.upper()}] Client credentials configured: {bool(client_id and client_secret)}"
        )
        
        async with httpx.AsyncClient() as client:
            token_response = await client.post(
                config['token_url'],
                data={
                    'client_id': client_id,
                    'client_secret': client_secret,
                    'code': code,
                    'redirect_uri': callback_url,
                    'grant_type': 'authorization_code',
                },
                headers={'Accept': 'application/json'}
            )
            
            logger.info(f"📊 [{provider.upper()}] Token response status: {token_response.status_code}")
            
            if token_response.status_code != 200:
                logger.error(f"❌ [{provider.upper()}] Token exchange failed!")
                
                # Parse error response for user-friendly message
                error_msg = "Authentication failed"
                try:
                    error_data = token_response.json()
                    # Facebook error format: {"error": {"message": "...", "type": "..."}}
                    if 'error' in error_data:
                        if isinstance(error_data['error'], dict):
                            error_msg = error_data['error'].get('message', error_msg)
                            # Special handling for Facebook's "error validating web secret"
                            if provider == 'facebook' and 'validating' in error_msg.lower() and 'secret' in error_msg.lower():
                                error_msg = "Invalid App Secret. Please update FACEBOOK_APP_SECRET in your .env file with the correct secret from Facebook Developer Console."
                        else:
                            error_msg = str(error_data['error'])
                    # Google/other providers: {"error": "...", "error_description": "..."}
                    elif 'error_description' in error_data:
                        error_msg = error_data['error_description']
                    elif 'error' in error_data:
                        error_msg = error_data['error']
                except (ValueError, KeyError, TypeError):
                    error_msg = f"Authentication failed (HTTP {token_response.status_code})"
                
                # Provider and status only: the body can echo codes, tokens or user details (#1582).
                logger.error(f"OAuth token exchange failed for {provider}: HTTP {token_response.status_code}")
                
                # Redirect to frontend with error
                redirect_url = _safe_error_redirect_base(oauth_state)
                params = urlencode({'error': f'{provider.title()} login failed: {error_msg}'})
                return RedirectResponse(url=_with_query(redirect_url, params))
            
            token_data = token_response.json()
            access_token = token_data.get('access_token')
            
            if not access_token:
                logger.error(f"❌ [{provider.upper()}] No access token in response!")
                redirect_url = _safe_error_redirect_base(oauth_state)
                params = urlencode({'error': f'{provider.title()} login failed: No access token received'})
                return RedirectResponse(url=_with_query(redirect_url, params))
            
            logger.info(f"✅ [{provider.upper()}] Access token received")
            
            # Get user info from provider
            logger.info(f"🔍 [{provider.upper()}] Fetching user info...")
            user_info = await get_user_info(provider, access_token, config)
            logger.info(f"📊 [{provider.upper()}] User info result: {user_info is not None}")
        
        # Validate we got user info (email is now always set, even if placeholder for Facebook)
        if not user_info:
            logger.error(f"❌ [{provider.upper()}] Could not retrieve user info")
            redirect_url = _safe_error_redirect_base(oauth_state)
            params = urlencode({'error': f'{provider.title()} login failed: Could not retrieve user information'})
            return RedirectResponse(url=_with_query(redirect_url, params))
    
    except Exception as e:  # noqa: BLE001 - redirect browser cleanly on any unexpected OAuth failure
        # Exception type only: the message can carry URLs, tokens or response text (#1582).
        logger.error(f"Unexpected error during {provider} OAuth: {type(e).__name__}")
        redirect_url = _safe_error_redirect_base(oauth_state)
        params = urlencode({'error': f'{provider.title()} login failed: {e!s}'})
        return RedirectResponse(url=_with_query(redirect_url, params))
    
    # Get or create user. A verified-email conflict (an existing account owns
    # this email under a different identity) surfaces as a friendly error
    # redirect rather than a raw 409.
    try:
        user = get_or_create_user(
            db=db,
            email=user_info['email'],
            provider=provider,
            oauth_id=user_info['oauth_id'],
            full_name=user_info.get('full_name'),
            avatar_url=user_info.get('avatar_url'),
            username=user_info.get('username'),
            email_verified=bool(user_info.get('email_verified')),
        )
    except HTTPException as exc:
        redirect_url = _safe_error_redirect_base(oauth_state)
        params = urlencode({'error': exc.detail})
        return RedirectResponse(url=_with_query(redirect_url, params))

    # Clean up state token
    db.delete(oauth_state)
    db.commit()
    
    # Create JWT token (sub must be string, not int)
    jwt_token = create_access_token(data={"sub": str(user.user_id)})
    
    # Redirect to frontend with token
    # On HuggingFace/production, frontend and backend are same domain - use relative path
    # On local dev, frontend is separate server - use FRONTEND_URL
    frontend_url = os.getenv('FRONTEND_URL', '')
    
    # If FRONTEND_URL is localhost or not set, assume same-domain deployment (HuggingFace)
    if not frontend_url or 'localhost' in frontend_url:
        # Use relative redirect (works on HuggingFace where both are same domain)
        redirect_url = oauth_state.redirect_uri or '/'
    else:
        # Use absolute URL for separate frontend server
        redirect_url = oauth_state.redirect_uri or frontend_url
    
    # Defense-in-depth: redirect_uri was validated at /login, but never append
    # the token to a target that isn't provably safe.
    if not is_safe_redirect(redirect_url):
        logger.warning("Refusing token redirect to unsafe target: {}", redirect_url)
        redirect_url = '/'

    # Append token as URL parameter
    params = urlencode(auth_redirect_params(jwt_token, user, provider))
    full_redirect_url = f"{redirect_url}?{params}" if '?' not in redirect_url else f"{redirect_url}&{params}"
    
    return RedirectResponse(url=full_redirect_url)


async def get_user_info(provider: str, access_token: str, config: dict) -> dict:
    """Get user information from OAuth provider"""
    
    async with httpx.AsyncClient() as client:
        headers = {'Authorization': f'Bearer {access_token}'}
        
        user_info = {}
        
        if provider == 'huggingface':
            resp = await client.get(config['userinfo_url'], headers=headers)
            data = resp.json()
            user_info = {
                'email': data.get('email'),
                # whoami-v2 returns camelCase `emailVerified`; the OIDC
                # /oauth/userinfo endpoint uses snake_case. Accept either.
                'email_verified': bool(data.get('emailVerified') or data.get('email_verified')),
                'oauth_id': str(data.get('id')),
                'full_name': data.get('fullname') or data.get('name'),
                'avatar_url': data.get('avatarUrl'),
                'username': data.get('name'),
            }
        
        elif provider == 'google':
            resp = await client.get(config['userinfo_url'], headers=headers)
            data = resp.json()
            user_info = {
                'email': data.get('email'),
                # Google v2 userinfo returns `verified_email`; OIDC returns
                # `email_verified`. Accept either.
                'email_verified': bool(
                    data.get('verified_email') or data.get('email_verified')
                ),
                'oauth_id': data.get('id'),
                'full_name': data.get('name'),
                'avatar_url': data.get('picture'),
                'username': data.get('email', '').split('@')[0],
            }
        
        elif provider == 'facebook':
            # Facebook requires appsecret_proof for server-side API calls
            # Generate HMAC-SHA256 hash of access token using app secret
            app_secret = os.getenv('FACEBOOK_APP_SECRET')
            if not app_secret:
                logger.error("❌ [FACEBOOK] FACEBOOK_APP_SECRET not configured!")
                return None
            
            # Create appsecret_proof
            appsecret_proof = hmac.new(
                app_secret.encode('utf-8'),
                access_token.encode('utf-8'),
                hashlib.sha256
            ).hexdigest()
            
            # Facebook uses access token as query parameter, not Bearer header
            # Add appsecret_proof for security
            userinfo_url_with_token = f"{config['userinfo_url']}&access_token={access_token}&appsecret_proof={appsecret_proof}"
            
            logger.info("🔍 [FACEBOOK] Requesting user info")
            
            try:
                resp = await client.get(userinfo_url_with_token)
                
                logger.info(f"📊 [FACEBOOK] API response status: {resp.status_code}")
                
                if resp.status_code != 200:
                    logger.error(f"❌ [FACEBOOK] Userinfo request failed: HTTP {resp.status_code}")
                    return None
                
                data = resp.json()
                logger.info("✅ [FACEBOOK] Parsed user info response")
                
                # Validate we got required data
                if not data.get('id'):
                    logger.error("❌ [FACEBOOK] Missing user ID in response")
                    return None
                
                
                # Facebook may not return email if permission not approved in App Review
                # Generate a placeholder email using Facebook ID if email not available
                email = data.get('email')
                if not email:
                    fb_id = data.get('id')
                    email = f"facebook_{fb_id}@communityone.placeholder"
                    logger.warning("⚠️  [FACEBOOK] No email returned; using a placeholder")
                
                user_info = {
                    'email': email,
                    # Graph API exposes no email-verification flag, and the email
                    # may be a synthetic placeholder — never treat it as verified
                    # for the purpose of merging into an existing account.
                    'email_verified': False,
                    'oauth_id': str(data.get('id')),
                    'full_name': data.get('name'),
                    'avatar_url': data.get('picture', {}).get('data', {}).get('url') if isinstance(data.get('picture'), dict) else None,
                    'username': data.get('name', '').replace(' ', '_').lower(),
                }
                logger.info("✅ [FACEBOOK] User info built")
                
            except Exception as e:  # noqa: BLE001 - return None so callback handles provider failure cleanly
                logger.error(f"❌ [FACEBOOK] Exception during user info fetch: {type(e).__name__}")
                return None
        
        elif provider == 'github':
            # Get user profile
            resp = await client.get(config['userinfo_url'], headers=headers)
            data = resp.json()
            
            # Resolve the primary email and its verified status from
            # /user/emails — the /user profile email alone carries no
            # verification signal.
            email = None
            email_verified = False
            resp_emails = await client.get('https://api.github.com/user/emails', headers=headers)
            if resp_emails.status_code == 200:
                emails = resp_emails.json()
                primary = next(
                    (e for e in emails if e.get('primary')),
                    emails[0] if emails else None,
                )
                if primary:
                    email = primary.get('email')
                    email_verified = bool(primary.get('verified'))
            if not email:
                # Fallback to the profile email; verification stays unknown.
                email = data.get('email')

            user_info = {
                'email': email,
                'email_verified': email_verified,
                'oauth_id': str(data.get('id')),
                'full_name': data.get('name'),
                'avatar_url': data.get('avatar_url'),
                'username': data.get('login'),
            }
        
        return user_info


@router.get("/me", response_model=UserResponse)
def get_current_user_info(
    request: Request,
    db: DbSession,
):
    """Get current authenticated user info"""
    
    # Get token from Authorization header
    auth_header = request.headers.get('Authorization')
    if not auth_header or not auth_header.startswith('Bearer '):
        raise HTTPException(status_code=401, detail="Not authenticated")
    
    token = auth_header.split(' ')[1]
    
    # Decode token and get user
    from api.auth import decode_access_token
    payload = decode_access_token(token)
    user_id = int(payload.get('sub'))  # Convert back to int for DB query
    
    user = db.query(User).filter(User.user_id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    
    return user


@router.patch("/profile", response_model=UserResponse)
def update_user_profile(
    profile_data: dict,
    request: Request,
    db: DbSession,
):
    """Update user profile (location preferences)"""
    
    # Get token from Authorization header
    auth_header = request.headers.get('Authorization')
    if not auth_header or not auth_header.startswith('Bearer '):
        raise HTTPException(status_code=401, detail="Not authenticated")
    
    token = auth_header.split(' ')[1]
    
    # Decode token and get user
    from api.auth import decode_access_token
    payload = decode_access_token(token)
    user_id = int(payload.get('sub'))
    
    user = db.query(User).filter(User.user_id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    
    # Update allowed fields
    allowed_fields = ['state', 'county', 'city', 'school_board', 'profile_completed']
    for field, value in profile_data.items():
        if field in allowed_fields and hasattr(user, field):
            setattr(user, field, value)
    
    user.updated_at = _utcnow_naive()
    db.commit()
    db.refresh(user)
    
    return user


@router.post("/logout")
def logout():
    """Logout endpoint (client-side token removal)"""
    return {"message": "Logged out successfully. Please remove the token from client."}
