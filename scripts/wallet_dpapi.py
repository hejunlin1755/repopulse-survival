#!/usr/bin/env python3
"""
Windows DPAPI-Protected EVM Wallet Manager & Read-Only On-Chain USDC Balance Checker.

Security properties:
- Generates a fresh secp256k1 EVM wallet using `eth_account`.
- Encrypts the private key at rest using Windows DPAPI (`CryptProtectData` in crypt32.dll),
  bound to the current Windows user account (CurrentUser scope).
- Plaintext private key is NEVER printed to stdout/stderr or written to disk.
- Only the public 0x address is exposed to data/wallet_public.json, data/ledger.json,
  and dashboard/index.html.
- On-chain balance checks use read-only public JSON-RPC (`eth_call` on USDC ERC-20 contracts).

Usage:
    python scripts/wallet_dpapi.py init
    python scripts/wallet_dpapi.py verify
    python scripts/wallet_dpapi.py check-balance
"""

from __future__ import annotations

import argparse
import base64
import ctypes
import ctypes.wintypes as wintypes
import datetime as dt
import json
import sys
import urllib.request
from pathlib import Path
from typing import Any, Dict

BASE_DIR = Path(__file__).resolve().parent.parent
SECRETS_DIR = BASE_DIR / "secrets"
DATA_DIR = BASE_DIR / "data"
DPAPI_FILE = SECRETS_DIR / "wallet.dpapi.json"
PUBLIC_FILE = DATA_DIR / "wallet_public.json"
LEDGER_FILE = DATA_DIR / "ledger.json"

CRYPTPROTECT_UI_FORBIDDEN = 0x01

# Public read-only RPCs & official native USDC contract addresses (6 decimals)
CHAINS = {
    "base": {
        "name": "Base",
        "rpc": "https://mainnet.base.org",
        "usdc_contract": "0x833589fCD6eDb6E08f4c7C32D4f71b54bdA02913",
        "decimals": 6,
    },
    "polygon": {
        "name": "Polygon",
        "rpc": "https://polygon-rpc.com",
        "usdc_contract": "0x3c499c542cEF5E3811e1192ce70d8cC03d5c3359",
        "decimals": 6,
    },
    "arbitrum": {
        "name": "Arbitrum One",
        "rpc": "https://arb1.arbitrum.io/rpc",
        "usdc_contract": "0xaf88d065e77c8cC2239327C5EDb3A432268e5831",
        "decimals": 6,
    },
}


class DATA_BLOB(ctypes.Structure):
    _fields_ = [
        ("cbData", wintypes.DWORD),
        ("pbData", ctypes.POINTER(ctypes.c_char)),
    ]


def dpapi_protect(plaintext: bytes, entropy: bytes = b"AgentSurvival100-DPAPI-v1") -> bytes:
    if sys.platform != "win32":
        raise RuntimeError("Windows DPAPI is only available on Windows.")

    crypt32 = ctypes.windll.crypt32
    kernel32 = ctypes.windll.kernel32

    in_buf = ctypes.create_string_buffer(plaintext, len(plaintext))
    in_blob = DATA_BLOB(len(plaintext), ctypes.cast(in_buf, ctypes.POINTER(ctypes.c_char)))

    ent_buf = ctypes.create_string_buffer(entropy, len(entropy))
    ent_blob = DATA_BLOB(len(entropy), ctypes.cast(ent_buf, ctypes.POINTER(ctypes.c_char)))

    out_blob = DATA_BLOB()
    ok = crypt32.CryptProtectData(
        ctypes.byref(in_blob),
        "AgentSurvival100 EVM Private Key",
        ctypes.byref(ent_blob),
        None,
        None,
        CRYPTPROTECT_UI_FORBIDDEN,
        ctypes.byref(out_blob),
    )
    if not ok:
        raise ctypes.WinError()

    try:
        return ctypes.string_at(out_blob.pbData, out_blob.cbData)
    finally:
        kernel32.LocalFree(out_blob.pbData)


def dpapi_unprotect(ciphertext: bytes, entropy: bytes = b"AgentSurvival100-DPAPI-v1") -> bytes:
    if sys.platform != "win32":
        raise RuntimeError("Windows DPAPI is only available on Windows.")

    crypt32 = ctypes.windll.crypt32
    kernel32 = ctypes.windll.kernel32

    in_buf = ctypes.create_string_buffer(ciphertext, len(ciphertext))
    in_blob = DATA_BLOB(len(ciphertext), ctypes.cast(in_buf, ctypes.POINTER(ctypes.c_char)))

    ent_buf = ctypes.create_string_buffer(entropy, len(entropy))
    ent_blob = DATA_BLOB(len(entropy), ctypes.cast(ent_buf, ctypes.POINTER(ctypes.c_char)))

    out_blob = DATA_BLOB()
    ok = crypt32.CryptUnprotectData(
        ctypes.byref(in_blob),
        None,
        ctypes.byref(ent_blob),
        None,
        None,
        CRYPTPROTECT_UI_FORBIDDEN,
        ctypes.byref(out_blob),
    )
    if not ok:
        raise ctypes.WinError()

    try:
        return ctypes.string_at(out_blob.pbData, out_blob.cbData)
    finally:
        kernel32.LocalFree(out_blob.pbData)


def cmd_init(force: bool = False) -> int:
    from eth_account import Account
    if DPAPI_FILE.exists() and not force:
        pub = json.loads(PUBLIC_FILE.read_text(encoding="utf-8"))
        print(f"[wallet_dpapi] Wallet already exists: {pub['address']} (use --force to overwrite)")
        return 0

    acct = Account.create()
    priv_bytes = bytes(acct.key)
    protected = dpapi_protect(priv_bytes)
    # Clear reference promptly
    del priv_bytes

    now_iso = dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")
    SECRETS_DIR.mkdir(parents=True, exist_ok=True)
    DATA_DIR.mkdir(parents=True, exist_ok=True)

    dpapi_record = {
        "version": 1,
        "scheme": "Windows-DPAPI-CurrentUser",
        "key_type": "EVM-secp256k1",
        "address": acct.address,
        "created_at_utc": now_iso,
        "ciphertext_b64": base64.b64encode(protected).decode("ascii"),
    }
    DPAPI_FILE.write_text(json.dumps(dpapi_record, indent=2), encoding="utf-8")

    public_record = {
        "address": acct.address,
        "created_at_utc": now_iso,
        "supported_networks": ["Base (USDC)", "Polygon (USDC)", "Arbitrum One (USDC)"],
        "dpapi_keystore": "secrets/wallet.dpapi.json",
    }
    PUBLIC_FILE.write_text(json.dumps(public_record, indent=2), encoding="utf-8")

    # Sync public address into ledger.json and clear payment-rail blocker
    if LEDGER_FILE.exists():
        ledger = json.loads(LEDGER_FILE.read_text(encoding="utf-8"))
        ledger["crypto_wallet"] = public_record
        ledger.setdefault("payment_links", {})["usdc_evm_address"] = acct.address
        ledger["blockers"] = [
            b for b in ledger.get("blockers", [])
            if "payment link" not in b.lower() and "stripe" not in b.lower()
        ]
        ledger.setdefault("daily_logs", []).append(
            {
                "timestamp_utc": now_iso,
                "day": 1,
                "event": f"Created Windows DPAPI-encrypted EVM wallet ({acct.address}) for Base/Polygon/Arbitrum USDC receipts.",
            }
        )
        LEDGER_FILE.write_text(json.dumps(ledger, indent=2, ensure_ascii=False), encoding="utf-8")

    print(f"[wallet_dpapi] Created DPAPI-encrypted EVM wallet successfully.")
    print(f"[wallet_dpapi] Public Address: {acct.address}")
    print(f"[wallet_dpapi] Encrypted Key:  {DPAPI_FILE} (Windows DPAPI CurrentUser; plaintext never written)")
    return 0


def cmd_verify() -> int:
    from eth_account import Account
    if not DPAPI_FILE.exists():
        print("[wallet_dpapi] No DPAPI keystore found. Run `init` first.", file=sys.stderr)
        return 1
    rec = json.loads(DPAPI_FILE.read_text(encoding="utf-8"))
    ct = base64.b64decode(rec["ciphertext_b64"])
    priv = dpapi_unprotect(ct)
    derived = Account.from_key(priv).address
    del priv

    if derived.lower() != rec["address"].lower():
        print("[wallet_dpapi] VERIFICATION FAILED: derived address mismatch!", file=sys.stderr)
        return 2

    print(f"[wallet_dpapi] VERIFIED OK: DPAPI decrypts cleanly and matches {derived}")
    return 0


def rpc_usdc_balance(rpc_url: str, contract: str, address: str, decimals: int) -> float | None:
    # balanceOf(address) selector = 0x70a08231 + 32-byte padded address
    addr_clean = address.lower().replace("0x", "").rjust(64, "0")
    data = "0x70a08231" + addr_clean
    body = json.dumps(
        {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "eth_call",
            "params": [{"to": contract, "data": data}, "latest"],
        }
    ).encode("utf-8")
    req = urllib.request.Request(
        rpc_url,
        data=body,
        headers={"Content-Type": "application/json", "User-Agent": "AgentSurvival100/1.0"},
    )
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            res = json.loads(resp.read().decode("utf-8"))
            raw_hex = res.get("result", "0x0")
            raw_int = int(raw_hex, 16)
            return round(raw_int / (10 ** decimals), 6)
    except Exception:
        return None


def cmd_check_balance() -> int:
    if not PUBLIC_FILE.exists():
        print("[wallet_dpapi] No public wallet file found. Run `init` first.", file=sys.stderr)
        return 1

    pub = json.loads(PUBLIC_FILE.read_text(encoding="utf-8"))
    address = pub["address"]
    balances: Dict[str, Any] = {}
    total_usdc = 0.0

    for key, cfg in CHAINS.items():
        bal = rpc_usdc_balance(cfg["rpc"], cfg["usdc_contract"], address, cfg["decimals"])
        balances[key] = {"network": cfg["name"], "usdc": bal}
        if bal is not None:
            total_usdc += bal

    out = {
        "checked_at_utc": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        "address": address,
        "total_usdc": round(total_usdc, 4),
        "chains": balances,
    }
    (DATA_DIR / "wallet_balance.json").write_text(json.dumps(out, indent=2), encoding="utf-8")
    print(f"[wallet_dpapi] Address={address} | Total USDC=${out['total_usdc']:.2f} | Chains={balances}")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Windows DPAPI EVM Wallet Manager")
    sub = parser.add_subparsers(dest="cmd", required=True)
    p_init = sub.add_parser("init", help="Generate a new EVM wallet encrypted with Windows DPAPI")
    p_init.add_argument("--force", action="store_true", help="Overwrite existing wallet")
    sub.add_parser("verify", help="Verify DPAPI decryption matches public address without printing key")
    sub.add_parser("check-balance", help="Check read-only on-chain USDC balance across Base/Polygon/Arbitrum")
    args = parser.parse_args()

    if args.cmd == "init":
        return cmd_init(force=args.force)
    if args.cmd == "verify":
        return cmd_verify()
    if args.cmd == "check-balance":
        return cmd_check_balance()
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
