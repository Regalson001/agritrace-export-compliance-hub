
import hashlib
import hmac
import json

from core.config import SECRET


def canonical_json(data):

    return json.dumps(
        data,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        default=str
    )


def create_seal(lot):

    snapshot = {
        key: value
        for key, value in lot.items()
        if key not in {"audit_events"}
    }

    digest = hashlib.sha256(
        canonical_json(snapshot).encode("utf-8")
    ).hexdigest()

    payload = {
        "version": 1,
        "lot_id": lot.get("lot_id"),
        "sha256": digest,
        "snapshot": snapshot
    }

    signature = hmac.new(
        SECRET.encode(),
        canonical_json(payload).encode("utf-8"),
        hashlib.sha256
    ).hexdigest()

    payload["signature"] = signature

    return {
        "sha256": digest,
        "payload": payload,
        "qr_text": canonical_json(payload)
    }


def verify_payload(payload):

    try:

        unsigned = {
            key: value
            for key, value in payload.items()
            if key != "signature"
        }

        expected_hash = hashlib.sha256(
            canonical_json(
                unsigned["snapshot"]
            ).encode("utf-8")
        ).hexdigest()

        hash_valid = hmac.compare_digest(
            expected_hash,
            unsigned["sha256"]
        )

        expected_signature = hmac.new(
            SECRET.encode(),
            canonical_json(unsigned).encode("utf-8"),
            hashlib.sha256
        ).hexdigest()

        signature_valid = hmac.compare_digest(
            expected_signature,
            payload["signature"]
        )

        return {
            "valid": hash_valid and signature_valid,
            "hash_valid": hash_valid,
            "signature_valid": signature_valid,
            "lot_id": payload.get("lot_id")
        }

    except (KeyError, TypeError, ValueError):

        return {
            "valid": False,
            "hash_valid": False,
            "signature_valid": False,
            "message": "Invalid provenance payload."
        }
