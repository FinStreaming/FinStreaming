# Local Transaction API JWT keys

This guide describes the local, non-production RSA keys used by the
Transaction API's RS256 bearer-token verifier. It documents the current
development setup; these keys and this issuer are not approved for production.

## Key files and identifiers

The API reads **public** verification keys from the directory configured by
`FINSTREAM_AUTH_PUBLIC_KEYS_DIR`. It loads files ending in `.pem`, and each
filename stem is the JWT `kid`:

| JWT `kid` | API public key | Matching local signing key |
| --- | --- | --- |
| `dev-key-2026-01` | `D:\FinStreaming\local-keys\public\dev-key-2026-01.pem` | `D:\FinStreaming\local-keys\private\dev-key-2026-01-private.pem` |
| `dev-key-2026-06` | `D:\FinStreaming\local-keys\public\dev-key-2026-06.pem` | `D:\FinStreaming\local-keys\private\dev-key-2026-06-private.pem` |

The public files contain PEM-encoded RSA public keys, not JWT headers. A public
key begins with `-----BEGIN PUBLIC KEY-----`. The corresponding JWT header uses
the matching algorithm and key identifier, for example:

```json
{"alg": "RS256", "kid": "dev-key-2026-01"}
```

The private keys were generated as PKCS#8 PEM files and stored separately from
the repository. They are **not passphrase-encrypted**; the local private-key
directory is access-controlled to the current Windows user, SYSTEM, and
Administrators. This is only a local development arrangement. Do not copy the
private keys into the repository, logs, tickets, or chat, and do not use them
for production.

## Generation method

The key pairs were generated locally with Python's `cryptography` package:

1. Generate an RSA private key with a 2048-bit modulus and public exponent
   `65537`.
2. Serialize the private key as PKCS#8 PEM into the private-key directory.
3. Serialize its matching public key as SubjectPublicKeyInfo PEM into the
   public-key directory.
4. Use the same key ID in the public filename and the token's `kid`.

The following PowerShell commands create the private-key directory and restrict
its Windows access permissions. Run them from a PowerShell session as the
Windows account that will use the keys:

```powershell
$privateDir = 'D:\FinStreaming\local-keys\private'
New-Item -ItemType Directory -Path $privateDir -Force | Out-Null
$account = [System.Security.Principal.WindowsIdentity]::GetCurrent().Name
icacls.exe $privateDir /inheritance:r /grant:r `
  "$($account):(OI)(CI)F" `
  'NT AUTHORITY\SYSTEM:(OI)(CI)F' `
  'BUILTIN\Administrators:(OI)(CI)F'
```

The following generator creates the two documented pairs. It refuses to
overwrite existing private keys. It replaces the corresponding public files,
so only use it when intentionally creating new development keys.

```powershell
Set-Location 'D:\FinStreaming\FinStreaming'
@'
from pathlib import Path

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa

public_dir = Path(r"D:\FinStreaming\local-keys\public")
private_dir = Path(r"D:\FinStreaming\local-keys\private")
key_ids = ("dev-key-2026-01", "dev-key-2026-06")
private_paths = [
    private_dir / f"{key_id}-private.pem"
    for key_id in key_ids
]

if any(path.exists() for path in private_paths):
    raise SystemExit("A private key already exists; refusing to overwrite it.")

public_dir.mkdir(parents=True, exist_ok=True)
private_dir.mkdir(parents=True, exist_ok=True)

for key_id, private_path in zip(key_ids, private_paths):
    private_key = rsa.generate_private_key(
        public_exponent=65537,
        key_size=2048,
    )
    private_path.write_bytes(
        private_key.private_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PrivateFormat.PKCS8,
            encryption_algorithm=serialization.NoEncryption(),
        )
    )
    public_key = private_key.public_key()
    (public_dir / f"{key_id}.pem").write_bytes(
        public_key.public_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PublicFormat.SubjectPublicKeyInfo,
        )
    )
    print(f"Generated RSA-2048 key pair for {key_id}.")
'@ | .\.venv\Scripts\python.exe -
```

The script prints only key IDs; it never prints key bytes. The private keys are
unencrypted, so the directory access control is important. A token issuer must
use the matching private key when signing and set that key's ID in the JWT
header. Generating keys alone does not issue tokens.

## Generate a local test token

The API has no token-issuing endpoint. For local manual testing, the separate
`D:\FinStreaming\local-keys\generate_dev_token.py` helper signs a five-minute
Administrator token with the `dev-key-2026-01` private key. It is stored
outside the repository and does not write the token to a file.

Capture its output in the same PowerShell session that will make the API
request:

```powershell
Set-Location 'D:\FinStreaming\FinStreaming'
$env:FINSTREAM_TEST_TOKEN = & .\.venv\Scripts\python.exe `
  'D:\FinStreaming\local-keys\generate_dev_token.py'
if ([string]::IsNullOrWhiteSpace($env:FINSTREAM_TEST_TOKEN)) {
  throw 'Local token generation failed.'
}
```

For `curl.exe`, use the environment variable in the authorization header:

```powershell
curl.exe -i 'http://127.0.0.1:8000/api/v1/transactions/550e8400-e29b-41d4-a716-446655440000' `
  -H "Authorization: Bearer $env:FINSTREAM_TEST_TOKEN"
```

For Swagger, display the value locally with `$env:FINSTREAM_TEST_TOKEN`, then
paste only the JWT value into **Authorize**—not the PowerShell expression and
not the `Bearer ` prefix. Never share the token; it is a short-lived credential.

## Configure and verify the API

From the repository root, set the public-key directory and source-layout import
path in the PowerShell session used to launch or test the API:

```powershell
$env:FINSTREAM_AUTH_PUBLIC_KEYS_DIR = 'D:\FinStreaming\local-keys\public'
$env:PYTHONPATH = 'services\transaction-api\src'
```

Verify that the API can parse the configured public keys without printing their
contents:

```powershell
.\.venv\Scripts\python.exe -c "from finstream_api.core.config import Settings; from finstream_api.security.token_verifier import TokenVerifier; TokenVerifier.from_settings(Settings()); print('Configured public keys loaded.')"
```

The verifier rejects an empty directory, malformed PEM files, non-RSA keys,
RSA keys smaller than 2048 bits, and tokens whose `kid` does not match a
configured public-key filename.

## Rotation

For rotation, add the new public key before signing tokens with its `kid`. Keep
both old and new public keys available during the overlap period. Remove the
old public key only after tokens signed with it can no longer be valid
(15-minute maximum token lifetime plus the approved 60-second clock skew).
Never replace a key's contents while continuing to use the same `kid`.
