from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse
from pydantic import Field

from .errors import GeoError
from .jobs import JobManager
from .language import compile_source, language_description
from .models import Contract, Graph
from .registry import capabilities
from .validation import validate_graph


class CompileRequest(Contract):
    source: str = Field(max_length=32768)


def create_app(catalog_path, jobs_root):
    @asynccontextmanager
    async def lifespan(app):
        app.state.manager = JobManager(catalog_path, jobs_root)
        yield
        app.state.manager.close()

    app = FastAPI(title="GeoSDK research runtime", version="0.1.0", lifespan=lifespan)

    @app.exception_handler(GeoError)
    async def geo_error(request: Request, exc: GeoError):
        status = 404 if exc.code in ("JOB_UNKNOWN", "RESOURCE_UNKNOWN") else 422
        return JSONResponse(status_code=status, content={"error": exc.as_dict()})

    @app.get("/health")
    def health():
        return {"status": "ok", "version": "0.1.0"}

    @app.get("/v1/capabilities")
    def get_capabilities():
        return {
            "operations": capabilities(),
            "language": language_description(),
            "graph_schema": Graph.model_json_schema(),
        }

    @app.get("/v1/resources")
    def resources(request: Request):
        return request.app.state.manager.catalog.public_resources()

    @app.post("/v1/compile")
    def compile_program(body: CompileRequest, request: Request):
        catalog = request.app.state.manager.catalog
        graph = validate_graph(compile_source(body.source), catalog)
        return {
            "graph": graph.model_dump(mode="json"),
            "graph_sha256": graph.digest(),
            "validation_scope": "program_contract_and_graph",
        }

    @app.post("/v1/validate")
    def validate(body: Graph, request: Request):
        catalog = request.app.state.manager.catalog
        graph = validate_graph(body, catalog)
        return {
            "graph": graph.model_dump(mode="json"),
            "graph_sha256": graph.digest(),
            "validation_scope": "program_contract_and_graph",
        }

    @app.post("/v1/jobs", status_code=202)
    def submit(body: Graph, request: Request):
        return request.app.state.manager.submit(body)

    @app.get("/v1/jobs/{job_id}")
    def get_job(job_id: str, request: Request):
        return request.app.state.manager.get(job_id)

    @app.get("/v1/jobs/{job_id}/outputs/{name}")
    def download(job_id: str, name: str, request: Request):
        path = request.app.state.manager.artifact(job_id, name)
        return FileResponse(path, filename=path.name)

    return app
