from dataclasses import asdict, dataclass

# HIGH: likely changes behaviour or hides something; look before loading.
# WARN: needs a human decision (custom code, pickle format, unpinned files).
# INFO: context worth knowing (pooling mode, prompts, template size).
SEVERITIES = ("HIGH", "WARN", "INFO")


@dataclass
class Finding:
    severity: str
    check: str
    path: str
    message: str
    detail: str = ""

    def to_dict(self):
        return asdict(self)


def worst(findings):
    for s in SEVERITIES:
        if any(f.severity == s for f in findings):
            return s
    return None
