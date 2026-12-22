# Security and data

Lucea Discover is an experimental prototype intended for a trusted environment. It is not ready for direct exposure to the Internet or for enforcing per-user document permissions.

- The administrator is created on first access. Do not expose the port to untrusted users before initialization.
- Sessions are stored in memory, expire after one hour and are lost on restart. Expired sessions are cleaned up periodically. An open page returns to sign-in when it next detects an invalid session. The application does not provide built-in TLS. Configure any reverse proxy separately.
- Access logs include search terms, which can contain sensitive information. File-opening tokens, browse paths and other query parameters are omitted from Lucea Discover's access logs. Folder browsing sends paths in the request body. Configure trusted proxies separately, including their access and request-body logs, and restrict and retain logs appropriately.
- Active Directory, per-document authorization and SMB ACL checks are not implemented. Anyone who can access Lucea Discover can search the indexed contents.
- The archive is mounted read-only, but the SQLite volume contains copies of extracted text, names, paths and settings. Protect the volume and backups with appropriate permissions.
- File access attempts to prevent traversal outside the archive and does not follow symbolic links. This is not a check of individual user permissions.
- Scans compare metadata and do not guarantee a consistent filesystem snapshot. Take particular care with removed mounts or archives that change during a scan.
- Third-party libraries process documents. The PDF process is isolated from the engine and has a timeout, but its observed memory threshold is sampled and disabled by default. It does not replace a hard operating system limit.

Dependency and license review, authentication hardening and security testing remain to be completed before Lucea Discover can be considered a stable public release.

For reporting a security issue, see [Contributing and reports](contributing.md#security-issues).
