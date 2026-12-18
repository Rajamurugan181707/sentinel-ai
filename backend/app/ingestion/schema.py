"""Maps the column names of different intrusion datasets onto one canonical feature set."""
import re

# canonical name -> normalised source names seen in CICIDS2017 (first) and CSE-CIC-IDS2018 (second)
_ALIASES = {
    "dst_port": ["destination_port", "dst_port"],
    "protocol": ["protocol"],
    "duration": ["flow_duration"],
    "fwd_pkts": ["total_fwd_packets", "tot_fwd_pkts"],
    "bwd_pkts": ["total_backward_packets", "tot_bwd_pkts"],
    "fwd_bytes": ["total_length_of_fwd_packets", "totlen_fwd_pkts"],
    "bwd_bytes": ["total_length_of_bwd_packets", "totlen_bwd_pkts"],
    "bytes_per_s": ["flow_bytes_s", "flow_byts_s"],
    "pkts_per_s": ["flow_packets_s", "flow_pkts_s"],
    "fwd_pkt_len_mean": ["fwd_packet_length_mean", "fwd_pkt_len_mean"],
    "bwd_pkt_len_mean": ["bwd_packet_length_mean", "bwd_pkt_len_mean"],
    "pkt_len_mean": ["packet_length_mean", "pkt_len_mean"],
    "pkt_len_std": ["packet_length_std", "pkt_len_std"],
    "iat_mean": ["flow_iat_mean"],
    "iat_std": ["flow_iat_std"],
    "fwd_iat_mean": ["fwd_iat_mean"],
    "bwd_iat_mean": ["bwd_iat_mean"],
    "fin_flags": ["fin_flag_count", "fin_flag_cnt"],
    "syn_flags": ["syn_flag_count", "syn_flag_cnt"],
    "rst_flags": ["rst_flag_count", "rst_flag_cnt"],
    "psh_flags": ["psh_flag_count", "psh_flag_cnt"],
    "ack_flags": ["ack_flag_count", "ack_flag_cnt"],
    "fwd_init_win": ["init_win_bytes_forward", "init_fwd_win_byts"],
    "bwd_init_win": ["init_win_bytes_backward", "init_bwd_win_byts"],
    "label": ["label"],
    "timestamp": ["timestamp"],
}
META = ("label", "timestamp")
FEATURES = [c for c in _ALIASES if c not in META]
REQUIRED = ("label", "duration", "fwd_pkts", "bwd_pkts", "fwd_bytes", "bwd_bytes")
_LOOKUP = {src: canon for canon, srcs in _ALIASES.items() for src in srcs}
_LOOKUP.update({c: c for c in _ALIASES})  # files already in canonical names, such as prepared exports


def normalise(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", name.strip().lower()).strip("_")


def detect_mapping(columns: list[str]) -> dict[str, str]:
    """source column -> canonical name. The first source column wins if two normalise alike."""
    mapping: dict[str, str] = {}
    taken: set[str] = set()
    for col in columns:
        canon = _LOOKUP.get(normalise(col))
        if canon and canon not in taken:
            mapping[col] = canon
            taken.add(canon)
    return mapping


def missing_required(mapping: dict[str, str]) -> list[str]:
    return [c for c in REQUIRED if c not in mapping.values()]


def validate_mapping(mapping: dict[str, str], columns: list[str]) -> None:
    allowed = set(_ALIASES)
    if any(src not in columns for src in mapping):
        raise ValueError("Mapping names a column that is not in the file")
    if any(dst not in allowed for dst in mapping.values()):
        raise ValueError("Mapping uses an unknown canonical feature")
    if len(set(mapping.values())) != len(mapping):
        raise ValueError("Two columns map to the same feature")
