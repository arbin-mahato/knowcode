import pytest
from app.services.parser.javascript import JavaScriptParser
from app.services.parser.python import PythonParser
from app.services.graph.builder import ProvenanceGraphBuilder
from app.models.all_models import Base, Symbol, File, Repository, Relationship, RelationshipType
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool
from uuid import uuid4

def test_javascript_call_extraction():
    parser = JavaScriptParser(is_typescript=True)
    code = b"""
    export function executePipeline(query: string) {
        const schema = getSchema(query);
        const result = runDuckDb(schema);
        return formatOutput(result);
    }
    """
    res = parser.parse(code)
    assert len(res.symbols) == 1
    sym = res.symbols[0]
    assert sym.name == "executePipeline"
    assert "getSchema" in sym.calls
    assert "runDuckDb" in sym.calls
    assert "formatOutput" in sym.calls

def test_python_call_extraction():
    parser = PythonParser()
    code = b"""
    def process_order(order_id):
        order = fetch_order(order_id)
        validate_order(order)
        return calculate_total(order)
    """
    res = parser.parse(code)
    assert len(res.symbols) == 1
    sym = res.symbols[0]
    assert sym.name == "process_order"
    assert "fetch_order" in sym.calls
    assert "validate_order" in sym.calls
    assert "calculate_total" in sym.calls

def test_get_impact_radius_and_calls():
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    with Session(engine) as session:
        repo_id = uuid4()
        repo = Repository(id=repo_id, url="https://github.com/org/repo", owner="org", name="repo")
        file_obj = File(id=uuid4(), repository_id=repo_id, path="src/pipeline.ts", language="TypeScript")
        callee_sym = Symbol(
            id=uuid4(), file_id=file_obj.id, name="getSchema", symbol_type="function",
            start_line=10, end_line=20, signature="function getSchema()"
        )
        caller_sym = Symbol(
            id=uuid4(), file_id=file_obj.id, name="executePipeline", symbol_type="function",
            start_line=25, end_line=40, signature="function executePipeline()"
        )
        call_rel = Relationship(
            id=uuid4(), repository_id=repo_id, source_type="symbol", source_id=str(caller_sym.id),
            target_type="symbol", target_id=str(callee_sym.id), relationship_type=RelationshipType.CALLS
        )
        session.add_all([repo, file_obj, callee_sym, caller_sym, call_rel])
        session.commit()

        builder = ProvenanceGraphBuilder(session)
        
        # Test impact radius on callee: caller should be found as impacted!
        impact = builder.get_impact_radius(repo_id, "getSchema")
        assert impact["symbol"]["name"] == "getSchema"
        assert impact["impacted_symbols_count"] == 1
        assert impact["impacted_symbols"][0]["name"] == "executePipeline"

        # Test symbol provenance: should include caller
        prov = builder.build_symbol_provenance(repo_id, callee_sym.id)
        assert any(e["relationship"] == "CALLS" for e in prov["edges"])
