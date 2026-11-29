"""Authoritative weighted Max-Cut score."""


def cut_weight(n, edges, labels):
    if not isinstance(labels, list) or len(labels) != n or any(
        type(label) is not int or label not in (0, 1) for label in labels
    ):
        raise ValueError("expected one binary integer label per vertex")
    return sum(weight for a, b, weight in edges if labels[a] != labels[b])
