import uuid

import networkx as nx

from app.core.graph import GraphService


class TopologyService:
    """Order affected tasks using topological sort or SCC layering."""

    def order(self, graph_service: GraphService, affected: set[uuid.UUID]) -> list[list[uuid.UUID]]:
        if not affected:
            return []

        subgraph = graph_service.graph.subgraph(affected).copy()
        if subgraph.number_of_nodes() == 0:
            return [list(affected)]

        if nx.is_directed_acyclic_graph(subgraph):
            ordered = list(nx.topological_sort(subgraph))
            return [ordered]

        sccs = list(nx.strongly_connected_components(subgraph))
        condensed = nx.condensation(subgraph, sccs)
        layer_order = list(nx.topological_sort(condensed))

        scc_list = list(sccs)
        layers: list[list[uuid.UUID]] = []
        for layer_idx in layer_order:
            component = scc_list[layer_idx]
            layers.append(list(component))
        return layers

    def direction_label(
        self, graph_service: GraphService, origin: uuid.UUID, target: uuid.UUID
    ) -> str:
        return graph_service.direction_between(origin, target) or "constraint"
