# GuideArena Forever addons

Read [catalog/forever.json](catalog/forever.json) from main. The public feed uses schemaVersion 1 and game wow-forever. Treat the complete pair as a compatibility check.

## Desktop clients

- Use id as the stable package key. Display name, author, category and upstream version verbatim. Compare sha256 for updates because version strings can be reused.
- Download only downloadUrl on this repository's GitHub Releases. Verify size in bytes and lowercase SHA-256 before extraction. A checksum verifies integrity, not trust in an upstream author.
- Reject absolute paths, traversal, links, device names, duplicates and unexpected folders. Stage files first, confirm toc under the declared folder, back up existing folders and replace only managed packages. Preserve SavedVariables.
- interfaces lists Forever interface numbers found in the manifest. No in-game testing is implied. dependencies is empty for this standalone feed. Preserve all MIT notices and author credits. source and licenseUrl point to the exact upstream revision.
- Cache the last valid response and use conditional requests. A missing entry should stop updates, never delete local files automatically.

## Maintenance

approved.json lists repository, TOC path and category. Review source ownership and redistribution terms before adding paths. Weekly and manual Actions runs read source ZIPs without executing them, include the upstream licence, validate the package, upload changed ZIPs and verify their hashes before committing the feed. Review Held messages in Actions. Credit and licence changes require review. To withdraw a package remove both its rule and feed entry, then review any existing release assets separately.
