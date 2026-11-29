"""Greedy Max-Cut baseline. See the adjacent greedy.variant.json descriptor."""


def solve(n, edges, seed, config):
    earlier = [[] for _ in range(n)]
    for a, b, weight in edges:
        low, high = sorted((a, b))
        earlier[high].append((low, weight))
    labels = []
    for neighbors in earlier:
        weights = [0, 0]
        for vertex, weight in neighbors:
            weights[labels[vertex]] += weight
        labels.append(int(weights[0] > weights[1]))
    return labels
