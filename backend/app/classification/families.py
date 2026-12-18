"""Groups dataset labels into threat categories, so attacks the model has seen a sibling of can still be named."""


def family(label: str) -> str:
    low = label.lower()
    if low == "benign":
        return "Benign"
    if "web attack" in low:
        return "Web attack"
    if "patator" in low or "brute" in low:  # web brute force is caught above
        return "Brute force"
    if "dos" in low:  # also matches DDoS
        return "DoS/DDoS"
    if "portscan" in low or "port scan" in low:
        return "Port scan"
    if "bot" in low:
        return "Botnet"
    if "infiltration" in low:
        return "Infiltration"
    if "heartbleed" in low:
        return "Heartbleed"
    return label  # an unknown label keeps its own class
