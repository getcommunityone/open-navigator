/**
 * The signed-in reader deletes their own account (#4294): `DELETE /me` (`api/routes/account.py`). It is all or nothing:
 * any error means nothing was deleted.
 */
import api from './api'

export async function deleteAccount(): Promise<void> {
  await api.delete('/me')
}
