# Proposal: Project Unicorn (synthetic demo document)

**Customer:** Tailspin Toys · **Users:** 250 office staff · **Duration:** 12 weeks

## Scope
1. Single sign-on to the customer's 12 SaaS applications with Entra ID.
2. Multi-factor authentication for all staff, with the Microsoft Authenticator app.
3. Enrol all 250 company laptops in Intune, with compliance policies.
4. Conditional Access policies that block sign-in from non-compliant devices.
5. Self-service password reset for all staff.

## Phases
- Design (weeks 1–3) — ends with **Design sign-off**
- Build (weeks 4–8)
- Pilot (weeks 9–10) with 20 users — ends with **Pilot complete**
- Rollout (weeks 11–12) — ends with **Go-live**

## Customer responsibilities
- Provide Global Administrator access for the duration of the project.
- Nominate the pilot users by the end of week 6.
- Hardware: laptops must run Windows 11 23H2 or later.

## Assumptions
- Licences (Microsoft 365 E3 + EMS E5) are already assigned.
- The 12 SaaS applications support SAML or OIDC.
