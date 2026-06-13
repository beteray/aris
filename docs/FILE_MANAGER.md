# Safe File Manager

A.R.I.S. includes a brokered safe file manager. It only operates inside allowed folders by default.

Allowed folders come from `data/config.json`:

```json
{
  "allowed_folders": [
    "%USERPROFILE%\\Desktop",
    "%USERPROFILE%\\Downloads",
    "%USERPROFILE%\\Documents"
  ]
}
```

The current project folder is also allowed so A.R.I.S. can work on this repository.

## Implemented Tools

- Read-only: allowed folders, list folder, search, info, text preview, large files, recent files, folder size, organize dry-run.
- Low-risk: create folder, create text file, open file/folder.
- Medium-risk: rename, copy, move, ZIP, extract ZIP, backup file/folder.
- High-risk: overwrite file after backup, move to the legacy-compatible local recycle store.
- Critical: permanent delete with ADMIN mode and typed confirmation.

The local recycle store is recoverable through undo. It is not the Windows Recycle Bin.

## Safety

The file manager blocks paths outside allowed folders, Windows/system folders, credential-like locations, and severe secret-looking text writes.
