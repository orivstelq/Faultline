# Final candidate publication checklist

All external actions require explicit authorization. Expected incremental spend is $0; verify account eligibility, hosted minutes and capacity before each restricted operation.

| Step | Destination and prerequisites | Recovery |
| --- | --- | --- |
| Commit and PR | Existing Faultline repository, release branch. Review binary-capable patch and preserve existing index. Authorize commit, push, PR and hosted workflow separately. | Preserve prior branch and immutable v0.2.0 tag. |
| Hosted CI | Pinned toolchain and matching native runners on exact PR head. Inspect automatic job triggers and cost before push. | Hold merge if any mandatory job fails or is skipped. |
| Stable release | Authorized merge and newly qualified stable bytes; check tag availability, manifests, provenance, native coverage, and signing limitations. | Never move a tag; retain prior verified release and stop dependent publication. |
| Action | Proposed dedicated repository `orivstelq/faultline-action`, verify name/terms and official release download before publishing pinned ref. | Hold dependent workflows and advise consumers to retain previous reviewed pin. |
| Homebrew | Proposed `orivstelq/homebrew-faultline`, verify real stable archive URLs and native formula installation before creating tap. | Keep previous formula pin available. |
| OCI images | Proposed `ghcr.io/orivstelq/faultline`, qualify non-root runtime and native platform digests, verify zero-cost registry allowance. | Hold promotion and retain previous verified digest. |
| Go and MCP | Verify release module resolution from a clean environment and qualify named MCP clients. | Retain prior released module pin; keep MCP experimental. |
| Website | Existing Faultline Pages deployment, verify build and link destinations. Approval includes deployment trigger. | Redeploy last verified static site if explicitly authorized. |

The candidate preview and all exports are local. No new destination is represented as existing. Do not send launch messages without separate authorization.

## Maintenance

After source changes, run `bash scripts/final_verify.sh`. The private evidence index links actual checksums and raw results. Do not copy raw evidence or private paths into public release assets. Compare source identities and rebuild affected artifacts before promotion. On a failed required check, preserve the first failure, diagnose it and retest without changing the acceptance threshold.
