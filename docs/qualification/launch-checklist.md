# Candidate launch checklist and decision boundaries

Candidate `0.3.0-rc.1` is local engineering material. No publication, hosted job or account change has occurred.

| Gate | Required evidence for release |
| --- | --- |
| Core correctness | Zero known false passes on mandatory deterministic cases; original fixture compatibility; bounded loopback, disabled proxy and redirect, canceled execution and redacted exports verified. |
| Consumers | Same required failure blocks the Python/PostgreSQL and Node/SQLite pipelines; correct controls pass; observer history guarantees documented. |
| Platform coverage | Native five-target CI on the exact approved source using `.github/go-version`, including Windows regular-file/read behavior and the explicit inability to publish an atomic `--report` there. Cross-compiled formats are insufficient to establish native behavior. |
| Reproducible packages | Two clean identical source snapshots, byte-identical archive/checksum sets, explicit package members and third-party notices. Local toolchain evidence is distinct from the pinned CI toolchain and future provenance. |
| Regression and reproduction | Explained cost drift, raw samples retained; deterministic reducer replay preserves the original predicate; stochastic recurrence recorded without a commit-order claim. |
| Accessibility and privacy | Chromium, Firefox and WebKit local browser parity, mobile and zoom reflow, keyboard, color contrast, local-only imports and reset checked. |
| Independent adoption | An unaffiliated engineer's authorized feedback against the [feedback form](adoption-feedback.md). Two self-authored fixtures establish portability only; actual adoption is unverified. |
| Distribution and publication | Developer ID signing/notarization for any distributed standalone macOS archives; native Linux/Windows qualification and unsigned package limitations; actual release/tag/provenance authorization and verified public links. |

Any false green, uncontained execution, leaked private values, unexplained compatibility drift or mismatched archive bytes blocks the release. A passing local engineering suite does not waive platform, approval or provenance requirements.

Separate approvals needed from the maintainer before any external work:

1. Approve the exact source tree and intended PR/commit, authorized remote push and bounded hosted native CI jobs with costs and repository visibility checked. The five-target matrix remains prepared locally. Do not change repository visibility to bypass the existing private-only candidate workflow.
2. Review all exact native results, vulnerability/advisory checks, consumer feedback, and archive checksums on the pinned compiler. Separately authorize any public version/tag update, website deployment, provenance generation or release staging. `public-release.yml` intentionally accepts only a verified stable tag and public repository. Keep `FAULTLINE_PUBLIC_RELEASE_ENABLED` disabled and `FAULTLINE_PUBLIC_RELEASE_TAG` unset unless explicitly approved for the exact stable version. Require protected `public-release` environment reviewer approval and manual dispatch on canonical main at the verified stable tag. RC archives are unpublished.
3. Authorize final publication separately after inspecting the exact draft assets, signatures and approval gates. Keep previous stable release links and records intact. macOS standalone public archives remain excluded until signing/notarization criteria are met.

Rollback: stop only your candidate consumer processes. Select the prior reviewed `v0.2.0` binary from a separate directory, verify `faultline version`, run the released example and re-open original v1/v2 reports. Preserve candidate artifacts in the team's own CI storage and restore the earlier trusted policy/required check configuration under separately approved repository settings. Do not overwrite existing files or tags.
