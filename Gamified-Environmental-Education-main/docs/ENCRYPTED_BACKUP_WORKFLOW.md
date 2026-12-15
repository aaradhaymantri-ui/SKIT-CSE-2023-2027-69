# S5 Encrypted Backup & Restore Workflow Design (`01–10 Dec`)

**Sprint / User Story:** `S5 - Backup, Security & Data` (25% Milestone — *Designed encrypted backup and restore workflow*)  
**Module Owner:** Aditya Porwal (Security & Testing)  
**Backend Implementation:** `backend/admin_routes.py` (`BACKUP_FORMAT`, `BACKUP_ALGORITHM`, `BACKUP_SCHEMA_VERSION`, `encrypt_backup_payload`, `decrypt_backup_payload`, `_inspect_backup_restore`, `POST /admin/backup/export`, `POST /admin/backup/verify`, `POST /admin/backup/restore`, `GET /admin/backup/schema`)  
**Frontend UI:** `frontend/src/pages/AdminBackupPage.jsx` (`/admin/backup`), `frontend/src/components/AdminBackupImport.jsx`

---

## 1. End-to-End Workflow Architecture

The encrypted backup and restore workflow is split into four admin-gated stages so operators can verify cryptographic integrity and inspect affected records before committing any database writes.

```mermaid
flowchart TD
    A["Admin opens /admin/backup or Import & Backup tab"] --> B["Stage 1: Export Snapshot (POST /admin/backup/export)"]
    B --> B1["Serialize non-secret user progress + catalogs"]
    B1 --> B2["Compute canonical JSON SHA-256 checksum"]
    B2 --> B3["Derive 256-bit key via PBKDF2-HMAC-SHA256 (100k iters, 16B salt)"]
    B3 --> B4["Encrypt with AES-256-GCM (12B nonce, AAD = BACKUP_FORMAT)"]
    B4 --> C["Download .json Encrypted Envelope"]

    C --> D["Stage 2: Pre-Restore Client Envelope Inspection"]
    D --> E["Stage 3: Dry-Run Server Verify (POST /admin/backup/verify)"]
    E --> E1{"AES-GCM Tag & SHA-256 Valid?"}
    E1 -- "No" --> E2["Reject HTTP 400 (Wrong passphrase / tampered file)"]
    E1 -- "Yes" --> E3["Preview matched users, skipped emails, XP delta (0 DB writes)"]

    E3 --> F["Stage 4: Commit Restore (POST /admin/backup/restore)"]
    F --> F1{"Mode"}
    F1 -- "Merge" --> F2["Keep max(current, backup) XP/Coins + union passed levels & badges"]
    F1 -- "Overwrite (Confirmed)" --> F3["Set XP/Coins to snapshot totals + record summary"]
```

---

## 2. Cryptographic Envelope Specification

| Field | Requirement / Format | Purpose |
| :--- | :--- | :--- |
| `format` | `"ecoquest-encrypted-backup-v1"` | Bound as AES-GCM Additional Authenticated Data (AAD); rejects mismatched envelopes. |
| `schemaVersion` | Integer (`1`) | Enforces deterministic forward/backward schema validation (`1 <= v <= BACKUP_SCHEMA_VERSION`). |
| `algorithm` | `"PBKDF2-HMAC-SHA256+AES-256-GCM"` | Documents key derivation (100,000 iterations) and authenticated cipher. |
| `salt` | 16 bytes, URL-safe base64 | Fresh CSPRNG per-export salt validated to exact 16-byte length on restore. |
| `nonce` | 12 bytes, URL-safe base64 | Fresh CSPRNG per-export GCM nonce validated to exact 12-byte length on restore. |
| `ciphertext` | Variable length, URL-safe base64 | Encrypted canonical JSON snapshot (`separators=(",", ":")`, `sort_keys=True`). |
| `checksum` | 64-char hex SHA-256 of canonical plaintext | Constant-time (`hmac.compare_digest`) integrity check after AES-GCM decryption. |
| `createdAt` | ISO-8601 UTC timestamp | Audit metadata shown in pre-restore envelope inspection. |

### Key Resolution & Secret Policy

1. Optional operator passphrase (minimum 8 characters) overrides the server key per backup file.
2. When no passphrase is supplied, key material resolves from `BACKUP_ENCRYPTION_KEY`, falling back to Flask `SECRET_KEY`.
3. Passphrases, server keys, `password_hash`, `recovery_answer_hash`, `backup_code_hash`, and `auth_session` records are **never** serialized into snapshots or returned in error messages.

---

## 3. Access Control Matrix

| Endpoint | Student (`user`) | Teacher (`teacher`) | Admin (`admin`) |
| :--- | :---: | :---: | :---: |
| `GET /admin/backup/schema` | `403` | `403` | `200` |
| `GET/POST /admin/backup/export` | `403` | `403` | `200` |
| `POST /admin/backup/verify` | `403` | `403` | `200` (Read-only) |
| `POST /admin/backup/restore` | `403` | `403` | `200` (Mutates DB) |
| `POST /admin/progress/import` | `403` | `403` | `200` (Mutates DB) |

---

## 4. Failure & Tamper Modes Covered

- Wrong passphrase or modified `ciphertext` / `nonce` / `salt` -> AES-GCM `InvalidTag` -> HTTP `400` without partial writes.
- Corrupted/modified `checksum` -> `hmac.compare_digest` mismatch -> HTTP `400`.
- Truncated/non-string base64 fields or invalid byte lengths (`len(salt) != 16`, `len(nonce) != 12`) -> HTTP `400`.
- Unsupported `format` or `schemaVersion` -> HTTP `400`.
- `overwrite` restore in the UI requires explicit confirmation checkbox before submission, and operators can run `POST /admin/backup/verify` first with zero side effects.
