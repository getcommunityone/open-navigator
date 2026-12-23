"""
Database models for authentication, user management, and social features
"""
import uuid
from datetime import datetime, timezone
from sqlalchemy import BigInteger, CheckConstraint, Column, Date, FetchedValue, Integer, SmallInteger, String, DateTime, Boolean, Text, Float, ForeignKey, Identity, Index, JSON, UniqueConstraint, Uuid, func, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import deferred

Base = declarative_base()


class User(Base):
    """User account model"""
    __tablename__ = "user"

    user_id = Column(Integer, primary_key=True, index=True)
    email = Column(String(255), unique=True, index=True, nullable=False)
    username = Column(String(100), unique=True, index=True, nullable=True)
    full_name = Column(String(255), nullable=True)
    # OAuth avatar URLs (esp. Google's lh3.googleusercontent.com) routinely
    # exceed 500 chars — use unbounded Text to avoid StringDataRightTruncation.
    avatar_url = Column(Text, nullable=True)
    
    # OAuth provider info
    oauth_provider = Column(String(50), nullable=True)  # 'huggingface', 'google', 'facebook', 'github'
    oauth_id = Column(String(255), nullable=True)  # Provider-specific user ID
    
    # Authentication
    hashed_password = Column(String(255), nullable=True)  # For email/password (optional)
    is_active = Column(Boolean, default=True)
    is_verified = Column(Boolean, default=False)
    # Operator/admin flag — gates the Admin area (Lighthouse report + batch jobs)
    # surfaced via the profile menu and the /admin route. See migration
    # packages/hosting/scripts/neon/migrations/110_add_user_is_admin.sql
    is_admin = Column(Boolean, nullable=False, default=False, server_default="false")
    
    # Location preferences
    state = Column(String(100), nullable=True)  # US State
    county = Column(String(100), nullable=True)  # County
    city = Column(String(100), nullable=True)  # City
    school_board = Column(String(255), nullable=True)  # School board/district
    
    # Profile completion
    profile_completed = Column(Boolean, default=False)
    
    # Timestamps
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    last_login = Column(DateTime, nullable=True)
    
    # User preferences (JSON stored as text)
    preferences = Column(Text, nullable=True)
    
    def __repr__(self):
        return f"<User {self.email}>"


class OAuthState(Base):
    """Temporary storage for OAuth state tokens (CSRF protection)"""
    __tablename__ = "contact_oauth_state"
    
    id = Column(Integer, primary_key=True, index=True)
    state_token = Column(String(255), unique=True, index=True, nullable=False)
    provider = Column(String(50), nullable=False)
    redirect_uri = Column(String(500), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    expires_at = Column(DateTime, nullable=False)
    
    def __repr__(self):
        return f"<OAuthState {self.provider} - {self.state_token[:8]}...>"


class ContactSubmission(Base):
    """One contact-form submission, kept privately for follow-up (#448).

    Grain: one row per accepted ``POST /api/contact/submit``. App-owned like
    ``user``: created by ``Base.metadata.create_all``, not dbt, and never copied by
    the local-to-Neon serving sync (see ``RUNTIME_OWNED`` in
    ``hosting.neon.sync_public_to_neon``). The public GitHub issue carries only
    ``contact_submission_id``; the sender's email lives here and nowhere public.
    No foreign keys. Retention: see
    ``web_docs/docs/development/contact-form-privacy.md``.
    """

    __tablename__ = "contact_submission"

    contact_submission_id = Column(Integer, Identity(), primary_key=True)
    created_at = Column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        server_default=func.now(),
        nullable=False,
    )
    sender_name = Column(Text, nullable=False)
    sender_email = Column(Text, nullable=True)  # nullable so retention can clear it
    subject = Column(Text, nullable=False)
    github_issue_number = Column(Integer, nullable=True)
    github_issue_url = Column(Text, nullable=True)

    def __repr__(self):
        return f"<ContactSubmission {self.contact_submission_id}>"


# ============================================================================
# SOCIAL FEATURES MODELS
# ============================================================================

# NOTE: the integer-keyed `organization` ORM entity was folded into the MDM
# golden record `mdm_organization` (a dbt mart, PK master_org_id — not an ORM
# table). Organizations are now followed by their text master_org_id via
# SocialFollow.target_uid; see api/routes/social.py and migration 093.


# NOTE: the integer-keyed `cause` ORM entity was retired in favour of the dbt tag
# taxonomy (a mart, PK tag_id text -- not an ORM table). Causes/topics are now
# followed by their text tag_id via SocialFollow.target_uid, exactly like
# organizations; see api/routes/social.py and migration 099.


# NOTE: the `Official` ORM entity (table contact_official) was retired by
# migration 052, which dropped the empty table. Officials data lives in per-state
# parquet gold files (data/gold/states/<ST>/contact_official.parquet), read directly
# by api/routes/search.py — never as a queryable table. The follow-an-official
# feature that depended on this model was orphaned (the frontend never called its
# routes) and was removed alongside it; see api/routes/social.py.


# ============================================================================
# FOLLOW RELATIONSHIPS (Many-to-Many)
# ============================================================================

class SocialFollow(Base):
    """A user following another entity (user, organization, tag, place, leader or topic).

    Consolidates the former user_follows / contact_official_follows /
    organization_follows / cause_follows tables into one polymorphic table.
    ``follower_id`` is always the acting user; ``target_type`` + the matching
    target key identify what is being followed.

    Two target-key columns coexist because targets are keyed differently:
      - integer-keyed targets ('user') use ``target_id``.
      - text-keyed targets use ``target_uid``: 'organization' =
        mdm_organization.master_org_id, 'tag' = tag.tag_id, and (#3569,
        api/routes/follows.py) 'place' = jurisdictions.jurisdiction_id,
        'leader' = person_government.person_id, 'topic' = curated topic slug.
    Exactly one of the two is set per row; uniqueness is enforced by the two
    partial indexes below.
    """
    __tablename__ = "social_follows"
    __table_args__ = (
        Index('uq_social_follow_intid', 'follower_id', 'target_type', 'target_id',
              unique=True, postgresql_where=text('target_uid IS NULL')),
        Index('uq_social_follow_uid', 'follower_id', 'target_type', 'target_uid',
              unique=True, postgresql_where=text('target_uid IS NOT NULL')),
        # Migration 120 (#3576): the weekly job reads the places and topics each reader has on.
        Index('idx_social_follows_notify_on', 'follower_id', 'target_type',
              postgresql_where=text('notify')),
        # Migration 120 (#3576): only a place or a topic can have email on.
        CheckConstraint("notify = false OR target_type IN ('place', 'topic')",
                        name="ck_social_follows_notify_target"),
    )

    # Allowed target_type values. target_id keys user; target_uid keys
    # organization (mdm_organization.master_org_id), tag (tag.tag_id), and
    # place / leader / topic (migration 118, #3569). The database CHECK
    # social_follows_target_type_check allows these plus 'official' (117
    # added 'tag', #1629; 118 added the three follow targets).
    # See web_docs/docs/development/social-follows.md.
    TARGET_TYPES = ("user", "organization", "tag", "place", "leader", "topic")
    UID_TARGET_TYPES = ("organization", "tag", "place", "leader", "topic")

    id = Column(Integer, primary_key=True, index=True)
    follower_id = Column(Integer, ForeignKey('user.user_id', ondelete='CASCADE'), nullable=False, index=True)
    target_type = Column(String, nullable=False, index=True)
    target_id = Column(Integer, nullable=True, index=True)
    target_uid = Column(String, nullable=True, index=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    # Migration 120 (#3576): for a place, it is in the weekly email; for a topic, it alerts. Off by default, so follows
    # made before 120 stay off. Deferred and server-defaulted, so the follow routes neither select nor insert them and
    # keep working on a database that hasn't run 120 yet (tests/db/test_follows_db.py runs them without 120); the
    # unsubscribe route and the email jobs read them.
    notify = deferred(Column(Boolean, nullable=False, server_default=text("false")))
    notify_changed_at = deferred(Column(DateTime(timezone=True), nullable=True, server_default=FetchedValue()))
    # With eager defaults off, an insert neither sends these two columns nor asks for them back (RETURNING).
    __mapper_args__ = {"eager_defaults": False}

    def __repr__(self):
        key = self.target_uid if self.target_uid is not None else self.target_id
        return f"<SocialFollow user:{self.follower_id} -> {self.target_type}:{key}>"


# ============================================================================
# FEED PERSONALIZATION MODELS
# ============================================================================
# Operational user-preference tables, first made for the old feed-setup screen. Like User /
# SocialFollow these are ORM-managed public-schema tables (NOT dbt marts),
# auto-created by Base.metadata.create_all in api/database.py at startup. All
# three cascade-delete with their owning user.


class UserLocation(Base):
    """A location a user follows in their feed, at a chosen `shared_level`.

    `name` is the human label (e.g. "Tuscaloosa, AL"); the resolved geo columns
    are filled in from the place typeahead selection (all nullable). One row per
    location; `is_primary` marks the one synced into User.city/county/state.
    """
    __tablename__ = "user_locations"

    id = Column(Integer, primary_key=True, autoincrement=True, index=True)
    user_id = Column(Integer, ForeignKey('user.user_id', ondelete='CASCADE'), nullable=False, index=True)
    name = Column(String(255), nullable=False)  # e.g. "Tuscaloosa, AL"
    # One of street | district | city | county | state
    shared_level = Column(String(20), nullable=False, default='city')
    is_primary = Column(Boolean, default=False)

    # Resolved geo (all nullable — filled from the typeahead selection)
    state_code = Column(String(2), nullable=True)
    state = Column(String(100), nullable=True)
    county = Column(String(100), nullable=True)
    place_fips = Column(String(10), nullable=True)
    county_fips = Column(String(10), nullable=True)
    latitude = Column(Float, nullable=True)
    longitude = Column(Float, nullable=True)
    jurisdiction_id = Column(String(100), nullable=True)

    created_at = Column(DateTime, default=datetime.utcnow)

    # #2895: a place is saved once per user (favorites, /api/me/places). Rows with no jurisdiction_id don't collide.
    __table_args__ = (
        Index("uq_user_locations_user_jurisdiction", "user_id", "jurisdiction_id", unique=True),
    )

    def __repr__(self):
        return f"<UserLocation user:{self.user_id} {self.name} ({self.shared_level})>"


class UserLensPref(Base):
    """A topical lens a user has enabled for their feed (composite PK)."""
    __tablename__ = "user_lens_prefs"

    user_id = Column(Integer, ForeignKey('user.user_id', ondelete='CASCADE'), primary_key=True)
    lens_slug = Column(String(50), primary_key=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    def __repr__(self):
        return f"<UserLensPref user:{self.user_id} {self.lens_slug}>"


class UserSignalPref(Base):
    """A story signal a user has enabled for their feed (composite PK)."""
    __tablename__ = "user_signal_prefs"

    user_id = Column(Integer, ForeignKey('user.user_id', ondelete='CASCADE'), primary_key=True)
    signal_slug = Column(String(50), primary_key=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    def __repr__(self):
        return f"<UserSignalPref user:{self.user_id} {self.signal_slug}>"


# ============================================================================
# GEOSPATIAL FEATURES
# ============================================================================

class ProximityAlert(Base):
    """Geospatial alert for a user, monitoring a specific radius."""
    __tablename__ = "proximity_alerts"
    
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey('user.user_id', ondelete='CASCADE'), nullable=False, index=True)
    alert_name = Column(String(255), nullable=False)
    target_radius_meters = Column(Float, nullable=False)
    is_active = Column(Boolean, default=True)
    
    latitude = Column(Float, nullable=False)
    longitude = Column(Float, nullable=False)
    
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    updated_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))
    
    def __repr__(self):
        return f"<ProximityAlert user:{self.user_id} radius:{self.target_radius_meters}m>"


# ============================================================================
# DATA CENTER ACCOUNTABILITY
# ============================================================================

class JobApplicationLink(Base):
    """A job-application link for a data center project, kept by admins (DC-1.3, #248).

    Grain: one row per application URL. App-owned like ``user``: created by
    ``Base.metadata.create_all``, not dbt. The place is carried as text
    (state_code / state / city) rather than a FK to ``jurisdictions``, because dbt
    drops and rebuilds that relation. ``last_verified_at`` is set only by a check
    that reached a live page or by an admin confirming it by hand; a link is stale
    when it is null or more than 30 days old.
    """

    __tablename__ = "job_application_link"
    __table_args__ = (
        CheckConstraint(
            "last_check_status IN ('live', 'dead', 'error')",
            name="ck_job_application_link_check_status",
        ),
        CheckConstraint("length(state_code) = 2", name="ck_job_application_link_state_code"),
        Index("ix_job_application_link_place", "state_code", "city"),
    )

    job_application_link_id = Column(Integer, primary_key=True)
    project_name = Column(Text, nullable=False)
    employer = Column(Text, nullable=True)
    state_code = Column(String(2), nullable=False)
    state = Column(Text, nullable=True)
    city = Column(Text, nullable=True)
    url = Column(Text, nullable=False, unique=True)
    source_note = Column(Text, nullable=True)
    last_verified_at = Column(DateTime(timezone=True), nullable=True)
    last_checked_at = Column(DateTime(timezone=True), nullable=True)
    last_check_status = Column(String(5), nullable=True)
    last_http_status = Column(Integer, nullable=True)
    created_by_user_id = Column(
        Integer, ForeignKey("user.user_id", ondelete="SET NULL"), nullable=True, index=True
    )
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)
    updated_at = Column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    def __repr__(self):
        return f"<JobApplicationLink {self.job_application_link_id} {self.url}>"


# ============================================================================
# PROFILE CLAIMS (#1062)
# ============================================================================

def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class PersonClaim(Base):
    """A signed-in user's claim on an official's profile (#1062).

    Grain: one row per (person_id, user_id). ``person_id`` is the official's
    ``person_government.person_id`` (the OCD membership id) carried as text, not a
    FK, because dbt drops and rebuilds that relation. App-owned like ``user``:
    created by ``Base.metadata.create_all``. ``status`` is 'verified' only when the
    user's verified sign-in email hashes to the official's ``email_sha256``
    (``verified_via='official_email'``); otherwise 'pending' for manual review.
    """

    __tablename__ = "person_claim"
    __table_args__ = (
        UniqueConstraint("person_id", "user_id", name="uq_person_claim_person_user"),
        CheckConstraint(
            "status IN ('pending', 'verified', 'rejected')", name="ck_person_claim_status"
        ),
    )

    person_claim_id = Column(Integer, primary_key=True)
    person_id = Column(Text, nullable=False, index=True)
    user_id = Column(
        Integer, ForeignKey("user.user_id", ondelete="CASCADE"), nullable=False, index=True
    )
    status = Column(String(10), nullable=False, default="pending")
    verified_via = Column(String(32), nullable=True)
    note = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), default=_utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False)

    def __repr__(self):
        return f"<PersonClaim {self.person_claim_id} {self.person_id} {self.status}>"


class CommunitySiteClaim(Base):
    """A signed-in user's claim on a government's hosted community page (#3912).

    Grain: one row per (jurisdiction_id, user_id). ``jurisdiction_id`` is carried as text, not a FK, because
    ``public.jurisdictions`` is a view in the default serving mode (the same reason as ``community_site_takedown``).
    App-owned like ``person_claim``: created by ``Base.metadata.create_all``. ``status`` is 'verified' only when the
    user's sign-in email hashes to the ``email_sha256`` of a current official of that government
    (``verified_via='official_email'``, ``person_id`` that official); otherwise 'pending' for manual review.
    Neither the email nor any hash is stored here.
    """

    __tablename__ = "community_site_claim"
    __table_args__ = (
        UniqueConstraint("jurisdiction_id", "user_id", name="uq_community_site_claim_place_user"),
        CheckConstraint(
            "status IN ('pending', 'verified', 'rejected')", name="ck_community_site_claim_status"
        ),
    )

    community_site_claim_id = Column(Integer, primary_key=True)
    jurisdiction_id = Column(Text, nullable=False, index=True)
    user_id = Column(
        Integer,
        ForeignKey("user.user_id", ondelete="CASCADE", name="fk_community_site_claim_user"),
        nullable=False,
        index=True,
    )
    status = Column(String(10), nullable=False, default="pending")
    verified_via = Column(String(32), nullable=True)
    # The matching official (``person_government.person_id``), text with no FK: dbt rebuilds that relation.
    person_id = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), default=_utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False)

    def __repr__(self):
        return f"<CommunitySiteClaim {self.community_site_claim_id} {self.jurisdiction_id} {self.status}>"


class CommunitySiteStatement(Base):
    """A government's own links and short description on its hosted community page (#3912).

    Grain: one row per ``jurisdiction_id`` (the government). Written only by a user whose ``community_site_claim`` for
    that place is 'verified'; shown on the page as "From [government]", apart from the record, never over it. The GET
    route shows it only while the claim it was written under is still verified, so rejecting a claim hides it.
    ``jurisdiction_id`` is text with no FK, as on the claim and takedown tables (``public.jurisdictions`` is a view).
    ``links`` is a JSON list of ``{"label", "url"}`` (at most 5, https only). No email or name is stored.
    """

    __tablename__ = "community_site_statement"

    community_site_statement_id = Column(Integer, primary_key=True)
    jurisdiction_id = Column(Text, nullable=False, unique=True)
    community_site_claim_id = Column(
        Integer,
        ForeignKey(
            "community_site_claim.community_site_claim_id",
            ondelete="CASCADE",
            name="fk_community_site_statement_claim",
        ),
        nullable=False,
        index=True,
    )
    description = Column(Text, nullable=True)
    links = Column(JSON, nullable=False, default=list)
    created_at = Column(DateTime(timezone=True), default=_utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False)

    def __repr__(self):
        return f"<CommunitySiteStatement {self.community_site_statement_id} {self.jurisdiction_id}>"


class PersonProfileEdit(Base):
    """A proposed profile edit or feedback note from a claimant (#1062).

    Grain: one row per submission. Nothing is published automatically: every row
    starts 'pending' until the owner approves it.
    """

    __tablename__ = "person_profile_edit"
    __table_args__ = (
        CheckConstraint(
            "field IN ('title', 'biography', 'photo_url', 'feedback')",
            name="ck_person_profile_edit_field",
        ),
        CheckConstraint(
            "status IN ('pending', 'approved', 'rejected')",
            name="ck_person_profile_edit_status",
        ),
    )

    person_profile_edit_id = Column(Integer, primary_key=True)
    person_claim_id = Column(
        Integer,
        ForeignKey("person_claim.person_claim_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    field = Column(String(16), nullable=False)
    new_value = Column(Text, nullable=False)
    status = Column(String(10), nullable=False, default="pending")
    created_at = Column(DateTime(timezone=True), default=_utcnow, nullable=False)

    def __repr__(self):
        return f"<PersonProfileEdit {self.person_profile_edit_id} {self.field} {self.status}>"


# ============================================================================
# ORGANIZATION CLAIMS (#4316)
# ============================================================================


class OrganizationClaim(Base):
    """A signed-in user's claim on an organization's page (#4316).

    Grain: one row per (master_org_id, user_id). ``master_org_id`` is carried as text, not a FK, because dbt drops and
    rebuilds the organization tables (the same reason as ``person_claim.person_id``). App-owned like ``person_claim``:
    created by ``Base.metadata.create_all``. ``status`` is 'verified' only when the user's verified sign-in email is on
    the domain of the organization's own website as we hold it (``verified_via='website_domain'``); otherwise
    'pending' for review by hand.
    """

    __tablename__ = "organization_claim"
    __table_args__ = (
        UniqueConstraint("master_org_id", "user_id", name="uq_organization_claim_org_user"),
        CheckConstraint(
            "status IN ('pending', 'verified', 'rejected')", name="ck_organization_claim_status"
        ),
    )

    organization_claim_id = Column(Integer, primary_key=True)
    master_org_id = Column(Text, nullable=False, index=True)
    user_id = Column(
        Integer, ForeignKey("user.user_id", ondelete="CASCADE"), nullable=False, index=True
    )
    status = Column(String(10), nullable=False, default="pending")
    verified_via = Column(String(32), nullable=True)
    note = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), default=_utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False)

    def __repr__(self):
        return f"<OrganizationClaim {self.organization_claim_id} {self.master_org_id} {self.status}>"


class OrganizationProfileEdit(Base):
    """One proposed edit, correction request or removal request on a claimed organization page (#4316).

    Grain: one row per submission. ``status`` starts 'pending'; only an approved description, website or contact is
    shown, labelled "From [organization]", apart from the record.
    """

    __tablename__ = "organization_profile_edit"
    __table_args__ = (
        CheckConstraint(
            "field IN ('description', 'website_url', 'contact', 'correction', 'removal')",
            name="ck_organization_profile_edit_field",
        ),
        CheckConstraint(
            "status IN ('pending', 'approved', 'rejected')",
            name="ck_organization_profile_edit_status",
        ),
    )

    organization_profile_edit_id = Column(Integer, primary_key=True)
    organization_claim_id = Column(
        Integer,
        ForeignKey("organization_claim.organization_claim_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    field = Column(String(16), nullable=False)
    new_value = Column(Text, nullable=False)
    status = Column(String(10), nullable=False, default="pending")
    created_at = Column(DateTime(timezone=True), default=_utcnow, nullable=False)

    def __repr__(self):
        return f"<OrganizationProfileEdit {self.organization_profile_edit_id} {self.field} {self.status}>"


# ============================================================================
# SPEAKER CLAIMS ON QUOTED COMMENTS (#1064)
# ============================================================================


class SpeakerClaim(Base):
    """A signed-in resident's request about a quoted public comment they made (#1064).

    Grain: one row per request. ``public_comment_id`` is ``public.public_comment.public_comment_id`` carried as text,
    not a FK, because dbt drops and rebuilds that relation (the same reason as ``person_claim.person_id``).
    ``requested_action`` is claim (add a full name or organization), correct (fix the attribution), hide (show "A
    resident"), remove (drop the quote; the recording link stays) or feedback. Every row starts ``pending``. A
    ``passage_speaker`` hide or remove (the id is a ``meeting_passage_speaker_id`` or ``meeting_speaker_intro_id``)
    clears that name at once, pending or approved (#1281). Comment hides still wait for approval. Nothing is enriched:
    ``display_name``, ``gist`` and ``note`` hold only what the person typed, and the row is theirs to delete. App-owned
    like ``user``: created by ``Base.metadata.create_all``.
    """

    __tablename__ = "speaker_claim"
    __table_args__ = (
        CheckConstraint(
            "requested_action IN ('claim', 'correct', 'hide', 'remove', 'feedback')",
            name="ck_speaker_claim_requested_action",
        ),
        CheckConstraint(
            "status IN ('pending', 'approved', 'rejected')", name="ck_speaker_claim_status"
        ),
        CheckConstraint(
            "comment_source IN ('public_comment', 'meeting_comment', 'passage_speaker')",
            name="ck_speaker_claim_comment_source",
        ),
        # Migration 132 (#4294): only a hide or remove may outlive the account that asked for it.
        CheckConstraint(
            "user_id IS NOT NULL OR requested_action IN ('hide', 'remove')",
            name="ck_speaker_claim_user_or_hidden",
        ),
        Index("ix_speaker_claim_comment_user", "public_comment_id", "user_id"),
    )

    speaker_claim_id = Column(Integer, primary_key=True)
    public_comment_id = Column(Text, nullable=False, index=True)
    # Which served relation the id is from: public.public_comment, public.meeting_comment (the id the data center
    # quotes carry as data_center_comment_id), or passage_speaker (meeting_passage_speaker_id or
    # meeting_speaker_intro_id, #1281).
    comment_source = Column(String(16), nullable=False)
    # Null once the account is deleted: a hide or remove stays in force without the person (api/account_deletion.py).
    user_id = Column(
        Integer, ForeignKey("user.user_id", ondelete="CASCADE"), nullable=True, index=True
    )
    requested_action = Column(String(10), nullable=False)
    status = Column(String(10), nullable=False, default="pending", server_default=text("'pending'"))
    confirms_meeting = Column(Boolean, nullable=False, default=False, server_default=text("false"))
    gist = Column(Text, nullable=True)  # what they remember saying, for manual verification
    display_name = Column(Text, nullable=True)  # full name or organization, for claim and correct
    note = Column(Text, nullable=True)  # correction details or feedback
    reviewed_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), default=_utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False)

    def __repr__(self):
        return f"<SpeakerClaim {self.speaker_claim_id} {self.requested_action} {self.status}>"


# ============================================================================
# EMAIL: WEEKLY EMAIL, ALERTS AND UNSUBSCRIBE (#3576)
# ============================================================================
# Migration packages/hosting/scripts/neon/migrations/120_email_and_alerts.sql creates the same tables with the same
# constraint names (Base.metadata.create_all builds them too). No email address is stored in any of them: the jobs
# read user.email at send time. Every row cascades with its user, so deleting the account deletes them all.
# Design: web_docs/docs/development/weekly-email-and-alerts-design.md ("Data").


class UserEmailPref(Base):
    """One reader's email settings: how often alerts go, and whether all email is off (``all_off_at``)."""

    __tablename__ = "user_email_pref"
    __table_args__ = (
        CheckConstraint(
            "alert_frequency IN ('weekly', 'daily', 'site')", name="ck_user_email_pref_alert_frequency"
        ),
    )

    user_id = Column(
        Integer, ForeignKey("user.user_id", ondelete="CASCADE", name="fk_user_email_pref_user"), primary_key=True
    )
    alert_frequency = Column(Text, nullable=False, default="weekly", server_default=text("'weekly'"))
    all_off_at = Column(DateTime(timezone=True), nullable=True)  # set = stop all email
    updated_at = Column(
        DateTime(timezone=True), nullable=False, default=_utcnow, onupdate=_utcnow, server_default=func.now()
    )

    def __repr__(self):
        return f"<UserEmailPref user:{self.user_id} {self.alert_frequency} all_off:{self.all_off_at is not None}>"


class EmailSend(Base):
    """One weekly or daily-alert email to one reader for one period (the week's Monday, or the day).

    The unique key (user_id, kind, period_key) is the claim: a second run, a retry or a parallel run can't send the same
    period again. A failed send is stored as 'failed', with no address.
    """

    __tablename__ = "email_send"
    __table_args__ = (
        CheckConstraint("kind IN ('weekly', 'alert_daily')", name="ck_email_send_kind"),
        CheckConstraint("status IN ('sent', 'failed')", name="ck_email_send_status"),
        # Migration 121 (#3577): tries for this row, so a failed send is retried only once.
        CheckConstraint("attempts >= 1", name="ck_email_send_attempts"),
        UniqueConstraint("user_id", "kind", "period_key", name="uq_email_send_user_kind_period"),
    )

    email_send_id = Column(BigInteger().with_variant(Integer, "sqlite"), Identity(), primary_key=True)
    user_id = Column(
        Integer, ForeignKey("user.user_id", ondelete="CASCADE", name="fk_email_send_user"), nullable=False
    )
    kind = Column(Text, nullable=False)
    period_key = Column(Date, nullable=False)
    status = Column(Text, nullable=False)
    provider_message_id = Column(Text, nullable=True)
    sent_at = Column(DateTime(timezone=True), nullable=False, default=_utcnow, server_default=func.now())
    attempts = Column(SmallInteger, nullable=False, default=1, server_default=text("1"))

    def __repr__(self):
        return f"<EmailSend {self.email_send_id} {self.kind} {self.period_key} {self.status}>"


class AlertMatch(Base):
    """A confirmed agenda item (``topic_upcoming``) for a topic a reader follows, in a place they follow.

    One row per (reader, item), so a match is never sent twice; ``email_send_id`` is the email that carried it.
    """

    __tablename__ = "alert_match"
    __table_args__ = (
        UniqueConstraint("user_id", "topic_upcoming_id", name="uq_alert_match_user_item"),
        Index("idx_alert_match_email_send", "email_send_id"),
    )

    alert_match_id = Column(BigInteger().with_variant(Integer, "sqlite"), Identity(), primary_key=True)
    user_id = Column(
        Integer, ForeignKey("user.user_id", ondelete="CASCADE", name="fk_alert_match_user"), nullable=False
    )
    topic_slug = Column(Text, nullable=False)
    topic_upcoming_id = Column(Text, nullable=False)
    jurisdiction_id = Column(Text, nullable=False)
    item_date = Column(Date, nullable=True)
    matched_at = Column(DateTime(timezone=True), nullable=False, default=_utcnow, server_default=func.now())
    email_send_id = Column(
        BigInteger().with_variant(Integer, "sqlite"),
        ForeignKey("email_send.email_send_id", ondelete="SET NULL", name="fk_alert_match_email_send"),
        nullable=True,
    )
    read_at = Column(DateTime(timezone=True), nullable=True)  # when the reader saw it on the alerts page (#4295)

    def __repr__(self):
        return f"<AlertMatch {self.alert_match_id} {self.topic_slug}>"


class EmailUnsubscribeEvent(Base):
    """The record that a reader stopped email: one place, one topic, or all, and how (link, one_click, settings)."""

    __tablename__ = "email_unsubscribe_event"
    __table_args__ = (
        CheckConstraint("scope IN ('place', 'topic', 'all')", name="ck_email_unsubscribe_event_scope"),
        CheckConstraint("via IN ('link', 'one_click', 'settings')", name="ck_email_unsubscribe_event_via"),
        CheckConstraint("(scope = 'all') = (target_uid IS NULL)", name="ck_email_unsubscribe_event_target"),
        Index("idx_email_unsubscribe_event_user", "user_id"),
    )

    email_unsubscribe_event_id = Column(BigInteger().with_variant(Integer, "sqlite"), Identity(), primary_key=True)
    user_id = Column(
        Integer,
        ForeignKey("user.user_id", ondelete="CASCADE", name="fk_email_unsubscribe_event_user"),
        nullable=False,
    )
    scope = Column(Text, nullable=False)
    target_uid = Column(Text, nullable=True)
    via = Column(Text, nullable=False)
    created_at = Column(DateTime(timezone=True), nullable=False, default=_utcnow, server_default=func.now())

    def __repr__(self):
        return f"<EmailUnsubscribeEvent {self.email_unsubscribe_event_id} {self.scope} via {self.via}>"


class UserPhone(Base):
    """One reader's number for text alerts (#3783, migration 122).

    ``confirmed_at`` is set only after the reader typed back the code we texted; no alert goes to an unconfirmed row.
    The code itself is never stored, only its HMAC (``confirm_code_hash``). STOP or account deletion removes the row.
    Never log ``phone_e164`` or a code.
    """

    __tablename__ = "user_phone"
    __table_args__ = (
        UniqueConstraint("phone_e164", name="uq_user_phone_phone_e164"),
        CheckConstraint("confirm_attempts >= 0", name="ck_user_phone_confirm_attempts"),
        CheckConstraint("codes_sent_count >= 0", name="ck_user_phone_codes_sent_count"),
    )

    user_id = Column(
        Integer, ForeignKey("user.user_id", ondelete="CASCADE", name="fk_user_phone_user"), primary_key=True
    )
    phone_e164 = Column(Text, nullable=False)
    consent_at = Column(DateTime(timezone=True), nullable=False)
    consent_version = Column(Text, nullable=False)
    confirmed_at = Column(DateTime(timezone=True), nullable=True)
    confirm_code_hash = Column(Text, nullable=True)
    confirm_code_expires_at = Column(DateTime(timezone=True), nullable=True)
    confirm_code_sent_at = Column(DateTime(timezone=True), nullable=True)
    confirm_attempts = Column(SmallInteger, nullable=False, default=0, server_default=text("0"))
    # Codes texted on codes_sent_on (UTC), to any number: at most 5 a day per account.
    codes_sent_on = Column(Date, nullable=True)
    codes_sent_count = Column(SmallInteger, nullable=False, default=0, server_default=text("0"))

    def __repr__(self):
        # Never the number.
        return f"<UserPhone user:{self.user_id} confirmed:{self.confirmed_at is not None}>"


class TextSend(Base):
    """One text alert to one reader for one day (#3783, migration 122). The unique key is the claim; holds no number."""

    __tablename__ = "text_send"
    __table_args__ = (
        CheckConstraint("status IN ('sent', 'failed')", name="ck_text_send_status"),
        UniqueConstraint("user_id", "period_key", name="uq_text_send_user_period"),
    )

    text_send_id = Column(BigInteger().with_variant(Integer, "sqlite"), Identity(), primary_key=True)
    user_id = Column(
        Integer, ForeignKey("user.user_id", ondelete="CASCADE", name="fk_text_send_user"), nullable=False
    )
    period_key = Column(Date, nullable=False)
    status = Column(Text, nullable=False)
    segments = Column(SmallInteger, nullable=True)
    provider_message_id = Column(Text, nullable=True)
    sent_at = Column(DateTime(timezone=True), nullable=False, default=_utcnow, server_default=func.now())

    def __repr__(self):
        return f"<TextSend {self.text_send_id} {self.period_key} {self.status}>"


# ============================================================================
# OBITUARIES (#3238, #3239)
# ============================================================================
# App-owned like contact_submission: created by Base.metadata.create_all, never copied by the serving sync
# (RUNTIME_OWNED in hosting.neon.sync_public_to_neon). The privacy rule: web_docs/docs/development/obituary-privacy.md.
# The person who died is shown by full name; every living person named in a notice keeps the normal rules (the served
# obituary_text is the copy the automatic check edited, #3240; submitted_text is private and never served).

#: JSON that is JSONB on Postgres and plain JSON elsewhere (the SQLite route tests).
_JSONB = JSON().with_variant(JSONB(), "postgresql")


class ObituaryPartner(Base):
    """A funeral home or organisation that may push obituary notices by API (#3239).

    Grain: one row per partner. Only a SHA-256 hash of the partner's API key is stored; the key itself is shown once,
    when an admin creates the partner (``POST /api/admin/obituary-partners``). A partner starts unverified.
    """

    __tablename__ = "obituary_partner"
    __table_args__ = (
        CheckConstraint("state_code IS NULL OR length(state_code) = 2", name="ck_obituary_partner_state_code"),
    )

    partner_id = Column(Uuid, primary_key=True, default=uuid.uuid4)
    name = Column(Text, nullable=False)
    website_url = Column(Text, nullable=True)
    city = Column(Text, nullable=True)
    state_code = Column(String(2), nullable=True)
    state = Column(Text, nullable=True)
    verified = Column(Boolean, nullable=False, default=False, server_default=text("false"))
    api_key_hash = Column(Text, nullable=False, unique=True)
    created_at = Column(DateTime(timezone=True), nullable=False, default=_utcnow, server_default=func.now())

    def __repr__(self):
        return f"<ObituaryPartner {self.partner_id} {self.name}>"


class Obituary(Base):
    """One obituary notice, released by its submitter under an open licence (#3239).

    Grain: one row per notice. Nothing is stored unless ``rights_confirmed`` is true (a CHECK). ``submitted_text`` is
    private and never served; ``obituary_text`` is the served copy, edited by the privacy check. ``source_partner_id``
    is null for a family submission. ``submitter_email`` is used only for removal and verification, and is nullable so
    retention can clear it.
    """

    __tablename__ = "obituary"
    __table_args__ = (
        CheckConstraint("rights_confirmed = true", name="ck_obituary_rights_confirmed"),
        CheckConstraint("license_type IN ('CC0', 'CC-BY-4.0')", name="ck_obituary_license_type"),
        CheckConstraint("status IN ('pending_review', 'published', 'archived')", name="ck_obituary_status"),
        CheckConstraint("photo_url IS NULL OR photo_url LIKE 'https://%'", name="ck_obituary_photo_https"),
        CheckConstraint("state_code IS NULL OR length(state_code) = 2", name="ck_obituary_state_code"),
        CheckConstraint("age IS NULL OR age BETWEEN 0 AND 150", name="ck_obituary_age"),
        Index("ix_obituary_place", "state_code", "city"),
    )

    id = Column(Uuid, primary_key=True, default=uuid.uuid4)
    slug = Column(Text, nullable=False, unique=True)
    full_name = Column(Text, nullable=False)
    birth_date = Column(Date, nullable=True)
    death_date = Column(Date, nullable=False)
    age = Column(SmallInteger, nullable=True)
    city = Column(Text, nullable=True)
    region = Column(Text, nullable=True)
    state_code = Column(String(2), nullable=True)
    state = Column(Text, nullable=True)
    submitted_text = deferred(Column(Text, nullable=False))  # private: never served
    obituary_text = Column(Text, nullable=False)
    photo_url = Column(Text, nullable=True)
    service_details = Column(_JSONB, nullable=True)  # {date, time, location_name, address, livestream_url}
    source_partner_id = Column(
        Uuid, ForeignKey("obituary_partner.partner_id", ondelete="SET NULL"), nullable=True, index=True
    )
    license_type = Column(Text, nullable=False, default="CC-BY-4.0", server_default=text("'CC-BY-4.0'"))
    rights_confirmed = Column(Boolean, nullable=False)
    status = Column(Text, nullable=False, default="pending_review", server_default=text("'pending_review'"))
    privacy_flags = Column(_JSONB, nullable=True)
    reviewed_at = Column(DateTime(timezone=True), nullable=True)
    reviewed_by = Column(Text, nullable=True)
    removed_at = Column(DateTime(timezone=True), nullable=True)
    submitter_email = Column(Text, nullable=True)  # private: removal and verification only
    published_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), nullable=False, default=_utcnow, server_default=func.now())
    updated_at = Column(DateTime(timezone=True), nullable=False, default=_utcnow, onupdate=_utcnow, server_default=func.now())

    def __repr__(self):
        return f"<Obituary {self.slug} {self.status}>"


class ObituaryRemovalRequest(Base):
    """A family's request to take a notice down (#3243).

    Grain: one row per request. ``requester_email`` and ``reason`` are private: shown to admins only, never served, and
    the email is cleared by retention after 90 days (``hosting.retention.obituary``). ``email_matches_submitter`` says
    whether the email equals the notice's submitter email when the request arrived; a request is honoured without it
    when the risk is plausible (AGENTS.md, "Correction and removal"). ``status`` is ``open`` until an admin archives
    the notice (``archived``) or dismisses the request (``dismissed``).
    """

    __tablename__ = "obituary_removal_request"
    __table_args__ = (
        CheckConstraint("status IN ('open', 'archived', 'dismissed')", name="ck_obituary_removal_request_status"),
        Index("ix_obituary_removal_request_status", "status", "created_at"),
    )

    request_id = Column(Uuid, primary_key=True, default=uuid.uuid4)
    obituary_id = Column(Uuid, ForeignKey("obituary.id", ondelete="CASCADE"), nullable=False, index=True)
    requester_email = Column(Text, nullable=True)  # private; nullable so retention can clear it
    reason = Column(Text, nullable=False)  # private
    email_matches_submitter = Column(Boolean, nullable=False, default=False, server_default=text("false"))
    status = Column(Text, nullable=False, default="open", server_default=text("'open'"))
    resolved_at = Column(DateTime(timezone=True), nullable=True)
    resolved_by = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), nullable=False, default=_utcnow, server_default=func.now())

    def __repr__(self):
        return f"<ObituaryRemovalRequest {self.request_id} {self.status}>"


# ============================================================================
# ASK THE CITY (#4059)
# ============================================================================
# App-owned like contact_submission: created by Base.metadata.create_all, never copied by the serving sync. Neither table
# holds who asked or who replied. Design: web_docs/docs/development/ask-the-city.md.


class CityQuestionAsk(Base):
    """When readers last opened a question for a place, so one city isn't asked again and again.

    Grain: one row per place, topic and question. A date and a count only.
    """

    __tablename__ = "city_question_ask"

    jurisdiction_id = Column(Text, primary_key=True)
    topic_slug = Column(Text, primary_key=True)
    question_key = Column(Text, primary_key=True)
    last_asked_on = Column(Date, nullable=False)
    ask_count = Column(Integer, nullable=False, default=1, server_default=text("1"))


class CityQuestionReply(Base):
    """A reply a reader got from a government, kept for the review queue (#4060) and never served.

    Grain: one row per reply sent in. Emails and phone numbers are removed from ``reply_text`` before it is stored.
    """

    __tablename__ = "city_question_reply"
    __table_args__ = (
        CheckConstraint("status IN ('pending', 'owner', 'confirmed', 'rejected')", name="ck_city_question_reply_status"),
        Index("ix_city_question_reply_place", "jurisdiction_id", "topic_slug", "status"),
    )

    city_question_reply_id = Column(Uuid, primary_key=True, default=uuid.uuid4)
    jurisdiction_id = Column(Text, nullable=False)
    topic_slug = Column(Text, nullable=False)
    question_key = Column(Text, nullable=False)
    reply_text = Column(Text, nullable=False)
    source_url = Column(Text, nullable=True)
    replied_on = Column(Date, nullable=True)
    status = Column(Text, nullable=False, default="pending", server_default=text("'pending'"))
    created_at = Column(DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc), server_default=func.now())
    # Set by the review queue (#4060): who decided ("page_check", "agent" or "owner"), why, and when.
    reviewed_by = Column(Text, nullable=True)
    review_reason = Column(Text, nullable=True)
    reviewed_at = Column(DateTime(timezone=True), nullable=True)


class UserNeighborhood(Base):
    """The one Census block group a reader follows (#4216, migration 134): about 600 to 3,000 people, never an address.

    Its own table, not ``social_follows``: follows are counted in public, this never is. Stopping clears both columns.
    ``block_group_geoid`` is a text key into the dbt-built ``census_block_group`` view, which can't carry a foreign key;
    the API checks it before saving. Never log ``block_group_geoid``.
    """

    __tablename__ = "user_neighborhood"
    __table_args__ = (
        CheckConstraint("length(block_group_geoid) = 12", name="ck_user_neighborhood_geoid"),
        CheckConstraint("(block_group_geoid IS NULL) = (followed_at IS NULL)", name="ck_user_neighborhood_both"),
    )

    user_id = Column(
        Integer, ForeignKey("user.user_id", ondelete="CASCADE", name="fk_user_neighborhood_user"), primary_key=True
    )
    block_group_geoid = Column(Text, nullable=True)
    followed_at = Column(DateTime(timezone=True), nullable=True)

    def __repr__(self):
        # Never the area.
        return f"<UserNeighborhood user:{self.user_id}>"


class NewsletterSignup(Base):
    """A pending email-only sign-up for one place's Our Town Weekly (#4251, migration 130).

    Grain: one row per (email, place) that has been asked to confirm and hasn't. Confirming (POST /api/newsletter/confirm)
    makes or finds the account, turns that place's weekly email on in ``social_follows`` and deletes this row; unconfirmed
    rows are deleted after 7 days. ``email`` is lower-case. Only the SHA-256 of the confirm token is stored. There is no
    foreign key on ``jurisdiction_id``: like ``social_follows.target_uid`` and ``city_question_*`` it is a text key into
    the dbt-built ``jurisdictions`` mart, which has no enforced key. Never log ``email`` or the token.
    """

    __tablename__ = "newsletter_signup"
    __table_args__ = (
        UniqueConstraint("email", "jurisdiction_id", name="uq_newsletter_signup_email_place"),
        UniqueConstraint("token_hash", name="uq_newsletter_signup_token_hash"),
        CheckConstraint("send_count >= 0", name="ck_newsletter_signup_send_count"),
        Index("ix_newsletter_signup_confirm_sent_at", "confirm_sent_at"),
    )

    newsletter_signup_id = Column(BigInteger().with_variant(Integer, "sqlite"), primary_key=True, autoincrement=True)
    email = Column(Text, nullable=False)
    jurisdiction_id = Column(Text, nullable=False)
    token_hash = Column(Text, nullable=False)
    consent_version = Column(Text, nullable=False)
    consented_at = Column(DateTime(timezone=True), nullable=False)
    created_at = Column(DateTime(timezone=True), nullable=False, default=_utcnow, server_default=func.now())
    confirm_sent_at = Column(DateTime(timezone=True), nullable=False)
    send_count = Column(SmallInteger, nullable=False, default=1, server_default=text("1"))

    def __repr__(self):
        return f"<NewsletterSignup {self.newsletter_signup_id} sent:{self.send_count}>"


class ErrorReport(Base):
    """A mistake a reader reported on a page, a record or a chat answer (#4284, migration 131). Never served.

    Grain: one row per distinct report still waiting; the same report sent again adds to ``report_count``. Nothing about
    who sent it is kept, and emails and phone numbers are removed from the typed text before it is stored. There is no
    foreign key on ``record_id``: like ``city_question_*`` it is a text key into dbt-built views, which have no enforced
    key. The ``chat_*`` columns are filled only for ``record_type = 'chat_answer'``: an answer is kept nowhere else.
    """

    __tablename__ = "error_report"
    __table_args__ = (
        CheckConstraint(
            "record_type IN ('meeting_summary', 'transcript', 'decision', 'meeting', 'chat_answer', 'page')",
            name="ck_error_report_record_type",
        ),
        CheckConstraint(
            "kind IN ('wrong_fact', 'wrong_place', 'wrong_person', 'wrong_date', 'out_of_date', 'missing', "
            "'not_in_sources', 'privacy', 'other')",
            name="ck_error_report_kind",
        ),
        CheckConstraint("status IN ('new', 'confirmed', 'fixed', 'rejected', 'duplicate')", name="ck_error_report_status"),
        CheckConstraint("report_count >= 1", name="ck_error_report_count"),
        CheckConstraint("(record_type = 'chat_answer') = (chat_answer IS NOT NULL)", name="ck_error_report_chat"),
        Index("ix_error_report_status_created", "status", "created_at"),
        Index("ix_error_report_record", "record_type", "record_id"),
    )

    error_report_id = Column(Uuid, primary_key=True, default=uuid.uuid4)
    record_type = Column(Text, nullable=False)
    record_id = Column(Text, nullable=True)
    kind = Column(Text, nullable=False)
    page_path = Column(Text, nullable=False)
    state_code = Column(Text, nullable=True)
    place = Column(Text, nullable=True)
    note = Column(Text, nullable=True)
    chat_question = Column(Text, nullable=True)
    chat_answer = Column(Text, nullable=True)
    chat_sources = Column(JSON(none_as_null=True).with_variant(JSONB(none_as_null=True), "postgresql"), nullable=True)
    chat_model = Column(Text, nullable=True)
    chat_prompt_version = Column(Text, nullable=True)
    status = Column(Text, nullable=False, default="new", server_default=text("'new'"))
    report_count = Column(Integer, nullable=False, default=1, server_default=text("1"))
    created_at = Column(DateTime(timezone=True), nullable=False, default=_utcnow, server_default=func.now())
    last_reported_at = Column(DateTime(timezone=True), nullable=False, default=_utcnow, server_default=func.now())
    reviewed_at = Column(DateTime(timezone=True), nullable=True)
    review_note = Column(Text, nullable=True)


class PartnerApiKey(Base):
    """Hashed data-access API key for a researcher, local official or legislature partner (#4768).

    Grain: one row per issued key. Created by ``Base.metadata.create_all``, never copied by the serving sync.
    Only the SHA-256 hash of the key is stored (``api_key_hash``), reusing the ``obituary_partner`` pattern; the raw
    key is returned once from ``POST /api/partners/api-key``.
    """

    __tablename__ = "partner_api_key"
    __table_args__ = (
        CheckConstraint(
            "partner_kind IN ('researcher', 'official', 'legislature')",
            name="ck_partner_api_key_kind",
        ),
    )

    partner_api_key_id = Column(Integer, primary_key=True)
    user_id = Column(
        Integer,
        ForeignKey("user.user_id", ondelete="CASCADE", name="fk_partner_api_key_user"),
        nullable=False,
        index=True,
    )
    partner_kind = Column(Text, nullable=False)
    api_key_hash = Column(Text, nullable=False, unique=True)
    created_at = Column(DateTime(timezone=True), nullable=False, default=_utcnow, server_default=func.now())
    revoked_at = Column(DateTime(timezone=True), nullable=True)

    def __repr__(self):
        return f"<PartnerApiKey {self.partner_api_key_id} {self.partner_kind}>"


class PartnerFeedback(Base):
    """Partner feedback stored privately for moderator triage before any public GitHub issue (#4770).

    Grain: one row per submission. Created by ``Base.metadata.create_all``, never copied by the serving sync.
    Nothing is published automatically: a moderator accepts (opening a GitHub issue with no partner email or name),
    rejects, or marks fixed via ``/api/admin/partner-feedback``.
    """

    __tablename__ = "partner_feedback"
    __table_args__ = (
        CheckConstraint(
            "partner_kind IN ('researcher', 'official', 'legislature')",
            name="ck_partner_feedback_kind",
        ),
        CheckConstraint(
            "status IN ('received', 'logged', 'fixed', 'rejected')",
            name="ck_partner_feedback_status",
        ),
        Index("ix_partner_feedback_status_created", "status", "created_at"),
    )

    partner_feedback_id = Column(Integer, primary_key=True)
    user_id = Column(
        Integer,
        ForeignKey("user.user_id", ondelete="CASCADE", name="fk_partner_feedback_user"),
        nullable=False,
        index=True,
    )
    partner_kind = Column(Text, nullable=False)
    about_path = Column(Text, nullable=False)
    body = Column(Text, nullable=False)
    status = Column(Text, nullable=False, default="received", server_default=text("'received'"))
    github_issue_number = Column(Integer, nullable=True)
    created_at = Column(DateTime(timezone=True), nullable=False, default=_utcnow, server_default=func.now())

    def __repr__(self):
        return f"<PartnerFeedback {self.partner_feedback_id} {self.partner_kind} {self.status}>"
