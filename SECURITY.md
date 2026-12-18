# Security policy

## Report privately

If you suspect disclosure of financial data, unexpected formula execution, unsafe file writes, a compromised package or another security issue, stop using the affected workflow with real data.

**[Report a vulnerability privately on GitHub](https://github.com/HasnainKhelil/variance-bridge/security/advisories/new)** while signed in. You can also open the repository’s Security tab and choose **Report a vulnerability**. If the button is unavailable, request a private contact in a public issue with only the words “Private security contact requested”. Keep all technical details private.

Once a private channel is established, include the following where safe.

- Package or installer version, source and operating system. Include the Python version for CLI or library reports.
- The affected entry point, expected behavior, observed impact and conditions required.
- Minimal reproduction using invented inputs. Include a file digest or redacted error message when useful. Do not send confidential files, tokens, paths containing personal information or executable attachments.
- Any known workaround and whether you want public credit once disclosure is coordinated.

Keep technical details private while maintainers verify impact and coordinate a fix. There is no guaranteed response time or bounty. Ordinary calculation questions without security implications belong in [the bug form](https://github.com/HasnainKhelil/variance-bridge/issues/new?template=bug.yml).

## Scope and versions

The current stable release is the primary target for fixes. Include reports about main and older versions when they may affect current users. Older releases have no guaranteed backport schedule. Check [GitHub Releases](https://github.com/HasnainKhelil/variance-bridge/releases) and [PyPI](https://pypi.org/project/variance-bridge/) for available versions.

Scope includes CSV handling, column mapping, desktop drag and drop, exported Excel, Markdown and PDF reports, dependency packaging, the Windows installer and release workflows. For a third-party dependency, coordinate with its upstream security team as well.

## Handling financial information

- Work in an access-controlled folder. The desktop and CLI process files locally. Exported reports can contain filenames, owners, comments, categories, dimensions, amounts, mappings and SHA-256 hashes. Assume all outputs and captured logs are sensitive.
- Review files before sharing. Replace the entire dataset with synthetic values for public examples. Renaming a customer or deleting one column may leave identifying details elsewhere.
- Treat unfamiliar spreadsheets and CSVs as untrusted. Avoid enabling external links, active content or macros. Import formula-like labels as text. The workbook is a snapshot. A successful tie-out cannot validate source accuracy or prove approval.
- Use an isolated Python environment. Check the [release](https://github.com/HasnainKhelil/variance-bridge/releases/latest) and compare the installer SHA-256 with the digest published there. Windows builds are unsigned. A matching checksum identifies bytes and does not authenticate the publisher independently.

~~~powershell
Get-FileHash -Algorithm SHA256 -LiteralPath .\VarianceBridge-Setup-0.4.1.exe
~~~

## Maintainer response

Acknowledge privately, preserve minimal evidence, reproduce in isolation and identify affected versions. If credentials were exposed, revoke or rotate them before continuing. Avoid copying private reports to public CI or issue threads. Prepare a focused patch with a sanitized regression test, review package and installer impact, then publish affected versions, mitigation, fixed version and appropriate credit in a coordinated [security advisory](https://github.com/HasnainKhelil/variance-bridge/security/advisories).
