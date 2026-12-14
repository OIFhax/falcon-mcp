# Falcon IDP GraphQL query reference

Use these examples with FalconPy `IdentityProtection.graphql`. Check schema before reuse in a changed tenant or release. `member_cid` belongs on the FalconPy service client used for an authorized child CID; the parent is queried without it. The service operation is `post_graphql`, `POST /identity-protection/combined/graphql/v1`.

## Count the same population consistently

```graphql
query {
  users: countEntities(types:[USER], archived:false)
  enabledUsers: countEntities(types:[USER], archived:false, enabled:true)
  weak: countEntities(types:[USER], archived:false, hasWeakPassword:true)
  weakEnabled: countEntities(types:[USER], archived:false, hasWeakPassword:true, enabled:true)
  exposed: countEntities(types:[USER], archived:false, hasExposedPassword:true)
  exposedEnabled: countEntities(types:[USER], archived:false, hasExposedPassword:true, enabled:true)
  duplicate: countEntities(types:[USER], archived:false, riskFactorTypes:[DUPLICATE_PASSWORD])
  weakPolicy: countEntities(types:[USER], archived:false, riskFactorTypes:[WEAK_PASSWORD_POLICY])
}
```

Read `response["body"]["data"]` only after confirming HTTP success and no GraphQL `errors`. A successful empty `data` object is not a valid zero count. Preserve Falcon response metadata when errors occur.

## Page and verify weak entities

```graphql
query {
  entities(types:[USER], archived:false, hasWeakPassword:true, first:100) {
    nodes {
      entityId
      riskScoreSeverity
      riskFactors { type severity }
      roles { type confirmed }
      ... on UserEntity { hasADDomainAdminRole inactive shared stale mostRecentActivity }
      accounts {
        __typename
        ... on ActiveDirectoryAccountDescriptor {
          enabled
          passwordAttributes {
            strength exposed aged mayExpire lastChange discoveryDate
            effectivePolicy { minLength complexityEnabled policyRankLevel sourceType }
          }
        }
      }
    }
    pageInfo { hasNextPage endCursor }
  }
}
```

For later pages, add `after:<JSON-encoded endCursor>` to the `entities` arguments. Require a new cursor whenever `hasNextPage=true`; deduplicate `entityId` in memory and compare the final unique count with `weak` from the first query. Aggregate before saving and omit `entityId` from the report. Re-run the count if the population changes during a long scan rather than silently accepting a mismatch.

## Interpretation checks

- `hasWeakPassword` and AD `strength=WEAK` are weak-password findings. They are not equivalent to `hasExposedPassword`, duplicate-password risk, or proof of account takeover.
- Disabled AD accounts may retain `strength=WEAK` while lacking a `WEAK_PASSWORD` risk factor. Count with `hasWeakPassword` and split enabled/disabled; do not use the risk factor alone as the total.
- `roles` and `hasADDomainAdminRole` are Falcon-reported context, not independently verified directory membership. `confirmed=false` or null requires extra caution. No-MFA and credential-theft risk factors also require independent verification.
- `effectivePolicy` describes the policy attached to the selected accounts, not every account in a CID. A stronger current policy does not prove existing passwords were changed. Some policy controls only evaluate new password changes/resets.
- If `hasExposedPassword` returns zero, phrase it as “no exposed-password flag returned in the successfully queried CIDs at this time,” not “no leaked credentials.”
- A 403/500, zero-entity dataset, and successful zero weak count are three distinct outcomes. Keep them separate in every table and total.

## Authoritative guidance

- [CrowdStrike Identity Protection password-risk overview](https://www.crowdstrike.com/tech-hub/identity-protection/addressing-password-risk-with-falcon-identity-protection/)
- [FalconPy member-CID authentication](https://github.com/CrowdStrike/falconpy/wiki/Authenticating-to-the-API)
- [NIST SP 800-63B password verifier requirements](https://pages.nist.gov/800-63-4/sp800-63b.html)
- [Microsoft Entra Password Protection for AD DS](https://learn.microsoft.com/en-us/entra/identity/authentication/concept-password-ban-bad-on-premises)
