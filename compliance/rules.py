
from core.config import MOISTURE_MAX

# DEMONSTRATION THRESHOLD ONLY.
# Real MRLs must be loaded from an authoritative,
# destination-specific regulatory source.

DEMO_MRL_LIMIT = 0.05


def evaluate_compliance(lot, metadata=None):

    metadata = metadata or {}

    findings = []

    moisture = float(lot["moisture_pct"])

    moisture_status = (
        "COMPLIANT"
        if moisture <= MOISTURE_MAX
        else "NON_COMPLIANT"
    )

    if moisture_status == "NON_COMPLIANT":

        findings.append({
            "code": "MOISTURE_LIMIT_EXCEEDED",
            "severity": "CRITICAL",
            "observed": moisture,
            "limit": MOISTURE_MAX
        })

    residue = metadata.get(
        "pesticide_residues_mg_kg"
    )

    if residue is None:

        mrl_status = "REVIEW"

    else:

        mrl_status = (
            "COMPLIANT"
            if float(residue) <= DEMO_MRL_LIMIT
            else "NON_COMPLIANT"
        )

        if mrl_status == "NON_COMPLIANT":

            findings.append({
                "code": "MRL_LIMIT_EXCEEDED",
                "severity": "CRITICAL",
                "observed": residue,
                "limit": DEMO_MRL_LIMIT
            })

    missing = []

    if metadata.get("pest_inspection_passed") is not True:
        missing.append("Pest inspection")

    if metadata.get("phytosanitary_certificate") is not True:
        missing.append("Phytosanitary certificate")

    phyto_status = (
        "COMPLIANT" if not missing else "REVIEW"
    )

    if missing:

        findings.append({
            "code": "PHYTO_EVIDENCE_MISSING",
            "severity": "WARNING",
            "missing": missing
        })

    if (
        moisture_status == "NON_COMPLIANT"
        or mrl_status == "NON_COMPLIANT"
    ):

        overall = "NON_COMPLIANT"

    elif (
        mrl_status == "REVIEW"
        or phyto_status == "REVIEW"
    ):

        overall = "REVIEW"

    else:

        overall = "COMPLIANT"

    return {
        "overall_status": overall,

        "moisture": {
            "status": moisture_status,
            "observed": moisture,
            "demo_limit": MOISTURE_MAX
        },

        "mrl": {
            "status": mrl_status,
            "observed": residue,
            "demo_limit": DEMO_MRL_LIMIT
        },

        "phytosanitary": {
            "status": phyto_status,
            "missing_evidence": missing
        },

        "findings": findings,

        "disclaimer": (
            "Demonstration rules. Verify actual "
            "destination-market requirements."
        )
    }
