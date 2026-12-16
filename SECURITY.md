# Security policy

## Scope and principles
RePort Engine processes only projects you own or are authorized to port (every input needs `report.manifest.json`).
It never bypasses DRM, anti-cheat, licensing, authentication or protective encryption, and never downloads private code.
Imported files are treated as untrusted data: nothing under a project's `input/` is executed. External tools run only
from pinned, hash-verified downloads (`tools.lock.json`); REA runs an allowlist of read-only commands; Blender runs only
our own scripts; Studio MCP tools that upload, publish or call Roblox cloud services are refused in code.

## Reporting a vulnerability
Please report privately via GitHub Security Advisories ("Report a vulnerability" on the repository) rather than a
public issue. Include affected version, reproduction steps and impact. We aim to acknowledge within 7 days.

## Supported versions
Only the latest `0.x` pre-release receives fixes while the project is alpha.

## Not in scope
Requests to add circumvention features (DRM, anti-cheat, licence checks, executors for third-party games) are declined.
