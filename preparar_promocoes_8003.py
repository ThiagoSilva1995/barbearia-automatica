"""Backup somente leitura da8003; nenhum comando de migração/reinício nesta ferramenta."""
import argparse
from datetime import datetime,timezone
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import uuid

DB="barbearia-uso-real-db-1"
DOCKER=["docker","--context","desktop-linux"]


def docker(*args,**kwargs):
    return subprocess.run(DOCKER+list(args),check=True,**kwargs)


def integrity_sql(tables):
    queries=[]
    for name in sorted(tables):
        if not re.fullmatch(r"[a-z_][a-z0-9_]*",name):raise RuntimeError("Nome de tabela não permitido.")
        queries.append("SELECT json_build_object('table','"+name+"','rows',count(*),'sha256',encode(sha256(convert_to(coalesce(string_agg(to_jsonb(t)::text,E'\\n' ORDER BY to_jsonb(t)::text),''),'UTF8')),'hex')) AS item FROM public.\""+name+"\" t")
    return "SELECT json_agg(item) FROM ("+" UNION ALL ".join(queries)+") q;"


def _preflight():
    result=docker("context","inspect","desktop-linux","--format","{{.Endpoints.docker.Host}}",capture_output=True,text=True)
    if result.stdout.strip()!="npipe:////./pipe/dockerDesktopLinuxEngine":raise RuntimeError("Engine Docker local obrigatório.")
    if os.getenv("FLY_APP_NAME") or os.getenv("FLY_MACHINE_ID"):raise RuntimeError("Recusado no Fly.io.")


def backup():
    _preflight()
    # Diretório privado fora do repositório e de qualquer contexto de build.
    root=Path(os.environ["LOCALAPPDATA"])/"BarbeariaBackups"/"promocoes-8003"
    folder=root/(datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")+"-"+uuid.uuid4().hex[:8])
    folder.mkdir(parents=True,exist_ok=False)
    sid=subprocess.run(["whoami","/user","/fo","csv","/nh"],check=True,capture_output=True,text=True).stdout.split(',')[-1].strip().strip('"')
    if not re.fullmatch(r"S-[0-9-]+",sid):raise RuntimeError("Não foi possível identificar ACL do usuário.")
    subprocess.run(["icacls",str(folder),"/inheritance:r","/grant:r","*"+sid+":(OI)(CI)F","*S-1-5-18:(OI)(CI)F"],check=True,capture_output=True)
    archive=folder/"banco-8003.dump"
    shell='export PGOPTIONS="-c default_transaction_read_only=on -c statement_timeout=60000"; exec psql -X -q -A -t -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d "$POSTGRES_DB"'
    process=subprocess.Popen(DOCKER+["exec","-i",DB,"sh","-c",shell],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,encoding="utf-8")
    try:
        process.stdin.write("BEGIN ISOLATION LEVEL REPEATABLE READ READ ONLY; SET LOCAL TIME ZONE 'UTC'; SELECT pg_export_snapshot();\n");process.stdin.flush()
        snapshot=process.stdout.readline().strip()
        if not re.fullmatch(r"[A-Fa-f0-9-]+",snapshot):raise RuntimeError("Snapshot consistente não foi obtido; nada foi migrado.")
        process.stdin.write("SELECT json_agg(tablename ORDER BY tablename) FROM pg_tables WHERE schemaname='public';\n");process.stdin.flush()
        tables=json.loads(process.stdout.readline())
        process.stdin.write(integrity_sql(tables)+"\n");process.stdin.flush()
        integrity=json.loads(process.stdout.readline())
        dump_shell='export PGOPTIONS="-c default_transaction_read_only=on -c statement_timeout=60000"; exec pg_dump --format=custom --no-owner --no-acl --snapshot='+snapshot+' -U "$POSTGRES_USER" -d "$POSTGRES_DB"'
        with archive.open("xb") as output:
            result=subprocess.run(DOCKER+["exec",DB,"sh","-c",dump_shell],stdout=output,stderr=subprocess.PIPE,timeout=120)
        if result.returncode:raise RuntimeError("pg_dump falhou; arquivo não aprovado para restauração.")
        process.stdin.write("COMMIT;\n");process.stdin.flush();process.stdin.close()
        process.wait(timeout=15)
        if process.returncode:raise RuntimeError("Snapshot do backup não foi concluído corretamente.")
        with archive.open("rb") as data:
            if data.read(5)!=b"PGDMP":raise RuntimeError("Formato de backup inesperado.")
        digest=hashlib.sha256(archive.read_bytes()).hexdigest()
        manifest={"source_container":DB,"created_utc":datetime.now(timezone.utc).isoformat(),"archive_sha256":digest,
                  "archive_bytes":archive.stat().st_size,"tables":tables,"source_integrity":integrity,"restore_verified":False}
        (folder/"manifesto.json").write_text(json.dumps(manifest,indent=2),encoding="utf-8")
        print(json.dumps({"backup":str(archive),"tables":len(tables),"sha256":digest,"restore_verified":False},ensure_ascii=False))
    finally:
        if process.poll() is None:
            try:process.stdin.write("ROLLBACK;\n");process.stdin.flush();process.stdin.close()
            except (BrokenPipeError,ValueError):pass
            process.terminate();process.wait(timeout=10)


def contexto():
    """Cópia revisável sem .env, banco, logs ou credenciais literais de fallback."""
    import ast
    import shutil
    source_root=Path(__file__).resolve().parent
    destination=Path(os.environ["LOCALAPPDATA"])/"BarbeariaPreparacao"/"promocoes-8003"/uuid.uuid4().hex
    destination.mkdir(parents=True,exist_ok=False)
    class Scrub(ast.NodeTransformer):
        changed=False
        def visit_Call(self,node):
            self.generic_visit(node)
            if (isinstance(node.func,ast.Attribute) and ast.unparse(node.func) in ("os.getenv","os.environ.get")
                    and len(node.args)>1 and isinstance(node.args[0],ast.Constant)
                    and isinstance(node.args[0].value,str) and isinstance(node.args[1],ast.Constant)
                    and any(k in node.args[0].value.upper() for k in ("PASSWORD","SENHA","SECRET","API_KEY"))):
                node.args[1]=ast.Constant(None);self.changed=True
            return node
    allowed={".py",".html",".css",".js",".json",".svg",".png",".jpg",".jpeg",".ico",".webp",".woff",".woff2",".ttf",".webmanifest"}
    manifest={}
    for source in (source_root/"app").rglob("*"):
        relative=source.relative_to(source_root)
        if (not source.is_file() or source.is_symlink() or source.suffix.lower() not in allowed
                or any(part.startswith(".") or part.lower() in ("__pycache__","uploads","media","logs") for part in relative.parts)
                or any(word in source.name.lower() for word in ("credential","service-account","secret",".env"))):continue
        if not source.resolve().is_relative_to(source_root):raise RuntimeError("Fonte fora do checkout.")
        target=destination/relative;target.parent.mkdir(parents=True,exist_ok=True)
        original=source.read_bytes();manifest[relative.as_posix()]=hashlib.sha256(original).hexdigest()
        if source.suffix==".py":
            content=original.decode("utf-8-sig");scrub=Scrub();tree=scrub.visit(ast.parse(content))
            target.write_text(ast.unparse(ast.fix_missing_locations(tree))+"\n" if scrub.changed else content,encoding="utf-8")
        else:shutil.copyfile(source,target)
    for name in (
        "migrar_promocoes.py",
        "migrar_historico_financeiro.py",
        "migrar_promocoes_8003.py",
        "migrar_alerta_diario_promocoes.py",
        "migrar_familia_agendamentos.py",
        "migrar_repescagem_10h.py",
        "migrar_avisos_promocionais.py",
        "migrar_avisos_8003.py",
        "promocoes_8003_app.py",
    ):
        source=source_root/name;shutil.copyfile(source,destination/name)
        manifest[name]=hashlib.sha256(source.read_bytes()).hexdigest()
    (destination/"Dockerfile").write_text("""FROM barbearia-automatica-app:latest AS dependencias
FROM scratch
COPY --from=dependencias /usr/ /usr/
COPY --from=dependencias /lib/ /lib/
COPY --from=dependencias /lib64/ /lib64/
COPY --from=dependencias /etc/ssl/certs/ /etc/ssl/certs/
WORKDIR /app
ENV PATH=/usr/local/bin:/usr/bin:/bin PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 LANG=C.UTF-8
COPY app/ ./app/
COPY migrar_promocoes.py migrar_historico_financeiro.py migrar_promocoes_8003.py migrar_alerta_diario_promocoes.py migrar_familia_agendamentos.py migrar_repescagem_10h.py migrar_avisos_promocionais.py migrar_avisos_8003.py promocoes_8003_app.py ./
EXPOSE 8000
CMD ["/usr/local/bin/python","-X","utf8","-B","-m","uvicorn","promocoes_8003_app:criar_app","--factory","--host","0.0.0.0","--port","8000"]
""",encoding="utf-8")
    (destination/"fontes.sha256.json").write_text(json.dumps(manifest,indent=2),encoding="utf-8")
    print(json.dumps({"contexto":str(destination),"fontes":len(manifest)},ensure_ascii=False))


def main():
    parser=argparse.ArgumentParser(description="Somente backup consistente/protegido, sem migração8003.")
    parser.add_argument("acao",choices=("backup","contexto"))
    args=parser.parse_args()
    if args.acao=="backup":backup()
    else:contexto()

if __name__=="__main__":main()
