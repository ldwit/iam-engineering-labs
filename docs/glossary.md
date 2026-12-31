# IAM glossary (plain English)

| Term | Meaning |
|------|---------|
| **Identity** | A record that represents a person or a system (service account, bot) |
| **Authentication (AuthN)** | Proving who you are (password, MFA, passkey) |
| **Authorization (AuthZ)** | Deciding what you're allowed to do |
| **IdP (Identity Provider)** | The system that authenticates users for other apps. Okta in these labs |
| **SSO (Single Sign-On)** | Sign in once at the IdP, then reach many apps |
| **MFA** | Multi-factor authentication: something you know + have + are |
| **SAML** | XML-based standard for SSO, common in enterprise apps |
| **OIDC** | OAuth 2.0-based standard for SSO, common in modern and mobile apps |
| **SCIM** | Standard API for creating, updating and removing users in an app automatically |
| **Joiner / Mover / Leaver (JML)** | The identity lifecycle: someone starts, changes role, leaves |
| **Birthright access** | Access everyone in a role gets automatically on day one |
| **Access creep** | Access piling up as people move roles without old access being removed |
| **RBAC** | Role-based access control: access granted through roles/groups, not individually |
| **Least privilege** | Give only the access needed, nothing more |
| **Access review / certification** | A periodic check where a reviewer confirms each person's access is still needed |
| **Remediation** | Removing or fixing access that a review or scan found to be wrong |
| **IGA** | Identity Governance and Administration: lifecycle, roles, reviews, policies in one platform |
| **SoD (Segregation of Duties)** | Rules stopping one person holding conflicting access (e.g. create and approve payments) |
| **Orphaned account** | An account with no matching active person |
| **Dormant account** | An account not used for a long time (e.g. 90 days) |
| **Non-human identity** | Service accounts, API keys, bots, workloads |
| **Permission set** | In AWS IAM Identity Center, a reusable set of permissions assigned to users/groups on accounts |
| **Group push** | Okta copies a group and its members into an app and keeps the copy up to date |
| **Identity source** | Where AWS IAM Identity Center gets its people from: its own list, or an IdP such as Okta |
| **Break-glass account** | An emergency way in that works when the IdP doesn't. Locked away, tested, and watched |
| **Source of truth** | The authoritative system for identity data, usually HR |
