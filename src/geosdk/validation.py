from collections import deque
from graphlib import CycleError, TopologicalSorter

from pydantic import ValidationError

from .errors import GeoError
from .models import Graph, Node, ResourceUse
from .registry import operation


def _normalize_nodes(graph: Graph, nodes: dict[str, Node]) -> list[Node]:
    normalized = []
    for node in graph.nodes:
        op = operation(node.operator)
        required = set(op.inputs) - set(op.optional_inputs)
        if not required <= set(node.inputs) or set(node.inputs) - set(op.inputs):
            raise GeoError("INPUT_SLOTS", "Unexpected or missing input slots", node_id=node.id)
        if node.output_type != op.output:
            raise GeoError(
                "OUTPUT_TYPE", "Declared output type does not match operation", node_id=node.id
            )
        for name, ref in node.inputs.items():
            upstream = nodes.get(ref.ref)
            if upstream is not None and upstream.output_type != op.inputs[name]:
                raise GeoError(
                    "INPUT_TYPE", "Input reference has the wrong type", node_id=node.id, input=name
                )
        try:
            params = op.params.model_validate(node.params).model_dump(mode="json")
        except ValidationError as exc:
            raise GeoError(
                "PARAMETER",
                "Invalid graph parameters",
                node_id=node.id,
                errors=exc.errors(include_url=False, include_input=False, include_context=False),
            ) from exc
        if node.operator.split(":")[1] in (
            "raster.add",
            "raster.subtract",
            "raster.multiply",
            "raster.divide",
            "raster.compare",
        ):
            if ("other" in node.inputs) == (params["scalar"] is not None):
                raise GeoError(
                    "PARAMETER", "Provide exactly one other raster or scalar", node_id=node.id
                )
        if "names" in params:
            names = params["names"]
            if any(not name.strip() for name in names) or len(names) != len(set(names)):
                raise GeoError("PARAMETER", "Names must be nonempty and unique", node_id=node.id)
        if "statistics" in params and len(params["statistics"]) != len(set(params["statistics"])):
            raise GeoError("PARAMETER", "Statistics must be unique", node_id=node.id)
        normalized.append(node.model_copy(update={"params": params}))
    return normalized


def _dependencies(nodes: dict[str, Node]) -> dict[str, list[str]]:
    return {key: sorted(v.ref for v in nodes[key].inputs.values()) for key in sorted(nodes)}


def _validate_global(graph: Graph, nodes: dict[str, Node], catalog) -> list[ResourceUse]:
    declarations = {resource.id: resource for resource in graph.resources}
    if len(declarations) != len(graph.resources):
        seen = set()
        for resource in graph.resources:
            if resource.id in seen:
                raise GeoError(
                    "RESOURCE_DUPLICATE", "Duplicate resource declaration", resource_id=resource.id
                )
            seen.add(resource.id)
    if len(nodes) != len(graph.nodes):
        seen_nodes = set()
        for node in graph.nodes:
            if node.id in seen_nodes:
                raise GeoError("NODE_DUPLICATE", "Duplicate node id", node_id=node.id)
            seen_nodes.add(node.id)

    used_resources = set()
    for node in graph.nodes:
        for ref in node.inputs.values():
            if ref.ref not in nodes:
                raise GeoError(
                    "NODE_REFERENCE",
                    "Input references unknown node",
                    node_id=node.id,
                    reference=ref.ref,
                )
        if node.operator in ("geo:raster.load:v1", "geo:vector.load:v1"):
            rid = str(node.params["resource_id"])
            kind = node.output_type
            decl = declarations.get(rid)
            if decl is None or decl.type != kind:
                raise GeoError(
                    "RESOURCE_TYPE",
                    "Resource declaration is absent or has wrong type",
                    resource_id=rid,
                )
            if catalog:
                actual = catalog.get(rid)
                if actual.type != kind:
                    raise GeoError(
                        "RESOURCE_TYPE", "Catalog resource has wrong type", resource_id=rid
                    )
                if decl.revision is not None and decl.revision != actual.revision:
                    raise GeoError(
                        "RESOURCE_REVISION", "Graph resource revision is stale", resource_id=rid
                    )
                if decl.sha256 is not None and decl.sha256 != actual.sha256:
                    raise GeoError(
                        "RESOURCE_REVISION", "Graph resource fingerprint is stale", resource_id=rid
                    )
                declarations[rid] = ResourceUse(
                    id=rid, type=kind, revision=actual.revision, sha256=actual.sha256
                )
            used_resources.add(rid)
    if set(declarations) != used_resources:
        raise GeoError("RESOURCE_UNUSED", "Every declared resource must be used")
    for ref in graph.outputs.values():
        if ref.ref not in nodes:
            raise GeoError("OUTPUT", "Output references an unknown node")
    try:
        TopologicalSorter(_dependencies(nodes)).prepare()
    except CycleError as exc:
        raise GeoError("GRAPH_CYCLE", "Graph must be acyclic") from exc

    reachable = set()
    pending = [ref.ref for ref in graph.outputs.values()]
    while pending:
        key = pending.pop()
        if key not in reachable:
            reachable.add(key)
            pending.extend(ref.ref for ref in nodes[key].inputs.values())
    if reachable != set(nodes):
        raise GeoError("GRAPH_UNUSED", "Graph contains nodes not reachable from outputs")
    return [declarations[k] for k in sorted(declarations)]


def _execution_order(graph: Graph, nodes: dict[str, Node]) -> list[Node]:
    """Schedule ready nodes in the original deterministic order for valid graphs."""
    counts: dict[str, int] = {}
    successors: dict[str, list[str]] = {}
    for key, parents in _dependencies(nodes).items():
        counts[key] = len(parents)
        for parent in parents:
            counts.setdefault(parent, 0)
            successors.setdefault(parent, []).append(key)
    ready = deque(key for key, count in counts.items() if count == 0 and key in nodes)
    emitted = set()
    order = []
    while ready:
        key = ready.popleft()
        emitted.add(key)
        order.append(nodes[key])
        for child in successors.get(key, []):
            counts[child] -= 1
            if counts[child] == 0:
                ready.append(child)
    # Let the executor report unavailable inputs at the point of use when preflight is disabled.
    order.extend(node for node in graph.nodes if node.id not in emitted)
    return order


def _prepare_graph(graph, catalog, *, enable_global_graph_validation, on_stage=None) -> Graph:
    if on_stage is not None:
        on_stage("node_validation")
    nodes = {node.id: node for node in graph.nodes}
    normalized = _normalize_nodes(graph, nodes)
    graph = graph.model_copy(update={"nodes": normalized})
    nodes = {node.id: node for node in normalized}
    if on_stage is not None:
        on_stage("global_validation" if enable_global_graph_validation else "graph_preparation")
    resources = (
        _validate_global(graph, nodes, catalog)
        if enable_global_graph_validation
        else graph.resources
    )
    return Graph(
        resources=resources,
        nodes=_execution_order(graph, nodes),
        outputs=graph.outputs,
    )


def validate_graph(graph: Graph, catalog=None) -> Graph:
    """重新检查不可信 JSON 图，返回物化默认参数与资源版本的独立图。"""
    return _prepare_graph(graph, catalog, enable_global_graph_validation=True)
