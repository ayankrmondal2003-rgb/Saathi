"""Give a Firebase account (or take away) one /admin role claim, leaving its other claims as they are.

Roles:
  admin  {"admin": true}  volunteer review (Volunteer review tab, /api/admin/applications...)
  ops    {"ops": true}    safety operations (Live incidents tab, /api/admin/incidents...)

An account can hold both. Run on your own computer with the Firebase service-account key (never commit it):

    cd backend
    .venv\\Scripts\\python.exe scripts\\set_admin_claim.py --key C:\\path\\to\\service-account.json --uid YOUR_UID
    .venv\\Scripts\\python.exe scripts\\set_admin_claim.py --key ... --uid YOUR_UID --role ops
    .venv\\Scripts\\python.exe scripts\\set_admin_claim.py --key ... --uid YOUR_UID --role ops --remove

--role defaults to admin, so the original commands keep working. Your UID is in Firebase console ->
Authentication -> Users. After granting, reload /admin: the page fetches a fresh ID token, so the new tab shows
without signing in again; the account's other sessions, such as the phone app, stay signed in. Removing a claim also revokes
the account's refresh tokens, so the old claim stops working at once (the server checks revocation); that signs the
account out everywhere, including the app.
"""
import argparse

import firebase_admin
from firebase_admin import auth, credentials

ROLES = ("admin", "ops")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--key", required=True, help="path to the Firebase service-account JSON")
    parser.add_argument("--uid", required=True, help="Firebase UID of the account")
    parser.add_argument("--role", choices=ROLES, default="admin", help="which claim to change (default: admin)")
    parser.add_argument("--remove", action="store_true", help="take the claim away instead")
    args = parser.parse_args()
    firebase_admin.initialize_app(credentials.Certificate(args.key))
    user = auth.get_user(args.uid)
    claims = dict(user.custom_claims or {})
    if args.remove:
        claims.pop(args.role, None)
    else:
        claims[args.role] = True
    auth.set_custom_user_claims(args.uid, claims or None)
    if args.remove:
        # Existing ID tokens keep the old claim until they expire; revoking makes the server refuse them now.
        auth.revoke_refresh_tokens(args.uid)
    held = ", ".join(r for r in ROLES if claims.get(r) is True) or "none"
    print(f"{'Removed' if args.remove else 'Granted'} {args.role} for {user.email or args.uid} "
          f"(roles now: {held}). Reload /admin to see it.")


if __name__ == "__main__":
    main()
