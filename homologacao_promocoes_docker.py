"""Controle exclusivo da homologação; não usa Compose ou recursos do uso real."""
import argparse
import ast
import hashlib
import http.client
import json
import os
from pathlib import Path
import shutil
import socket
import subprocess
import sys
import tempfile
import time

ROOT=Path(__file__).resolve().parent
DOCKER=["docker","--context","desktop-linux"]
NAME="barbearia-promocoes-homologacao"
NETWORK=NAME+"-rede"
VOLUME=NAME+"-dados"
IMAGE=NAME+":local"
BASE="barbearia-automatica-app:latest"
PURPOSE="promocoes-docker-homologacao-v1"
LABELS={"barbearia.homologacao":PURPOSE,"barbearia.workspace":hashlib.sha256(str(ROOT).casefold().encode()).hexdigest()}


def docker(*args,check=True,timeout=90):
    result=subprocess.run(DOCKER+list(args),capture_output=True,text=True,encoding="utf-8",errors="replace",timeout=timeout)
    if check and result.returncode:
        raise RuntimeError("Docker da homologação falhou: "+result.stderr.strip())
    return result


def preflight():
    if os.getenv("FLY_APP_NAME") or os.getenv("FLY_MACHINE_ID"):
        raise RuntimeError("Controlador recusado em ambiente Fly.io.")
    host=docker("context","inspect","desktop-linux","--format","{{.Endpoints.docker.Host}}").stdout.strip()
    if host!="npipe:////./pipe/dockerDesktopLinuxEngine":
        raise RuntimeError("É obrigatório usar o engine local do Docker Desktop.")
    docker("info","--format","{{.OSType}}")


def owned(kind,name):
    field=".Config.Labels" if kind=="container" else ".Labels"
    result=docker(kind,"inspect",name,"--format","{{json "+field+"}}",check=False)
    if result.returncode:
        if "no such" in result.stderr.casefold() or "not found" in result.stderr.casefold():return False
        raise RuntimeError("Não foi possível identificar o recurso da homologação.")
    labels=json.loads(result.stdout) or {}
    if any(labels.get(k)!=v for k,v in LABELS.items()):
        raise RuntimeError("Recurso sem os marcadores exclusivos; operação recusada: "+name)
    return True


def label_args():
    return [arg for key,value in LABELS.items() for arg in ("--label",key+"="+value)]


def port_of_container():
    result=docker("container","inspect",NAME,"--format","{{json .NetworkSettings.Ports}}")
    ports=json.loads(result.stdout).get("8000/tcp")
    if not ports or len(ports)!=1 or ports[0]["HostIp"]!="127.0.0.1":
        raise RuntimeError("Publicação fora do loopback recusada.")
    return int(ports[0]["HostPort"])


def free_port():
    for port in range(8010,8080):
        with socket.socket(socket.AF_INET,socket.SOCK_STREAM) as connection:
            try:connection.bind(("127.0.0.1",port))
            except OSError:continue
            return port
    raise RuntimeError("Nenhuma porta livre no intervalo reservado8010–8079.")


def snapshot_resources():
    identifiers=docker("ps","-q").stdout.split()
    if not identifiers:return {}
    lines=docker("inspect",*identifiers,"--format","{{.Id}}|{{.Name}}|{{.State.StartedAt}}").stdout.splitlines()
    return {parts[0]:parts[2] for line in lines if len(parts:=line.split("|"))==3 and parts[1]!="/"+NAME}


class NoCredentialDefaults(ast.NodeTransformer):
    changed=False
    def visit_Call(self,node):
        self.generic_visit(node)
        if (isinstance(node.func,ast.Attribute) and ast.unparse(node.func) in ("os.getenv","os.environ.get") and node.args
                and isinstance(node.args[0],ast.Constant) and isinstance(node.args[0].value,str)
                and any(s in node.args[0].value.upper() for s in ("PASSWORD","SENHA","SECRET","API_KEY"))):
            if len(node.args)>1 and isinstance(node.args[1],ast.Constant):
                node.args[1]=ast.Constant("homologacao-sem-credencial-real");self.changed=True
        return node


def build():
    docker("image","inspect",BASE,"--format","{{.Id}}")
    with tempfile.TemporaryDirectory(prefix="barbearia-promocoes-build-") as temporary:
        context=Path(temporary)
        copied=0
        allowed={".py",".html",".css",".js",".json",".svg",".png",".jpg",".jpeg",".ico",".webp",".woff",".woff2",".ttf",".webmanifest"}
        for source in (ROOT/"app").rglob("*"):
            relative=source.relative_to(ROOT)
            if (not source.is_file() or source.is_symlink() or source.suffix.lower() not in allowed
                    or any(part.startswith(".") or part.lower() in ("__pycache__","uploads","media","logs") for part in relative.parts)
                    or any(word in source.name.lower() for word in ("credential","service-account","secret",".env"))):continue
            if not source.resolve().is_relative_to(ROOT):raise RuntimeError("Fonte fora do checkout recusada.")
            target=context/relative;target.parent.mkdir(parents=True,exist_ok=True)
            if source.suffix==".py":
                text=source.read_text(encoding="utf-8-sig");tree=ast.parse(text,filename=str(relative))
                scrub=NoCredentialDefaults();tree=scrub.visit(tree)
                target.write_text(ast.unparse(ast.fix_missing_locations(tree))+"\n" if scrub.changed else text,encoding="utf-8")
            else:shutil.copyfile(source,target)
            copied+=1
        for name in ("migrar_promocoes.py","migrar_historico_financeiro.py","homologacao_promocoes.py"):
            shutil.copyfile(ROOT/name,context/name)
        (context/"Dockerfile").write_text("""FROM barbearia-automatica-app:latest AS dependencias
FROM scratch
COPY --from=dependencias /usr/ /usr/
COPY --from=dependencias /lib/ /lib/
COPY --from=dependencias /lib64/ /lib64/
COPY --from=dependencias /etc/ssl/certs/ /etc/ssl/certs/
WORKDIR /homologacao
ENV PATH=/usr/local/bin:/usr/bin:/bin PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 LANG=C.UTF-8
COPY app/ ./app/
COPY migrar_promocoes.py migrar_historico_financeiro.py homologacao_promocoes.py ./
EXPOSE 8000
CMD ["/usr/local/bin/python","-X","utf8","-B","homologacao_promocoes.py"]
""",encoding="utf-8")
        print("Construindo cópia selecionada:",copied,"fontes/recursos; sem .env/banco/dados existentes.",flush=True)
        result=docker("build","--pull=false","--network=none","--tag",IMAGE,str(context),check=False,timeout=300)
        if result.returncode:raise RuntimeError("Build isolado falhou: "+result.stderr[-5000:])
        print("Imagem exclusiva construída; dependências locais, sem download.",flush=True)


def wait_ready(port):
    deadline=time.monotonic()+70
    while time.monotonic()<deadline:
        try:
            connection=http.client.HTTPConnection("127.0.0.1",port,timeout=2)
            connection.request("GET","/health")
            response=connection.getresponse();body=response.read()
            valid=response.status==200 and response.getheader("X-Ambiente")==PURPOSE
            connection.close()
            if valid:return
        except (OSError,http.client.HTTPException):pass
        running=docker("container","inspect",NAME,"--format","{{.State.Running}}").stdout.strip()
        if running!="true":
            logs=docker("logs","--tail","30",NAME,check=False)
            raise RuntimeError("Inicialização isolada interrompida: "+logs.stdout[-2500:]+logs.stderr[-2500:])
        time.sleep(.5)
    raise RuntimeError("Homologação não ficou pronta no prazo; conferir somente seus logs.")


def start():
    before=snapshot_resources()
    if owned("container",NAME):
        if not owned("volume",VOLUME) or not owned("network",NETWORK):raise RuntimeError("Recursos próprios incompletos.")
        docker("start",NAME)
        port=port_of_container()
    else:
        if owned("volume",VOLUME) or owned("network",NETWORK):
            raise RuntimeError("Recursos antigos sem contêiner: nenhuma adoção/remoção automática será feita.")
        port=free_port();build()
        docker("network","create","--internal",*label_args(),NETWORK)
        docker("volume","create",*label_args(),VOLUME)
        docker("create","--name",NAME,*label_args(),"--network",NETWORK,"--publish",f"127.0.0.1:{port}:8000",
            "--mount",f"type=volume,source={VOLUME},target=/dados,volume-nocopy",
            "--read-only","--tmpfs","/tmp:rw,size=67108864","--cap-drop","ALL","--security-opt","no-new-privileges",
            "--pids-limit","128","--memory","512m","--cpus","1",
            "--env","HOMOLOGACAO_PROMOCOES=1","--env",f"HOMOLOGACAO_PORTA={port}",IMAGE)
        docker("start",NAME)
    wait_ready(port)
    after=snapshot_resources()
    if any(after.get(identifier)!=started for identifier,started in before.items()):
        raise RuntimeError("O estado de outro contêiner mudou durante a operação; conferir sem alterá-lo.")
    print(f"PRONTO: http://127.0.0.1:{port}/homologacao/promocoes",flush=True)
    print("Demais contêineres mantêm IDs e instantes de início. Banco manual novo/exclusivo; Evolution não conectada.",flush=True)


def verify_running():
    if not owned("container",NAME):raise RuntimeError("Homologação ainda não criada.")
    port=port_of_container();wait_ready(port)
    result=docker("exec",NAME,"/usr/local/bin/python","-X","utf8","-B","homologacao_promocoes.py","--verificar",check=False,timeout=180)
    print(result.stdout,flush=True)
    if result.returncode:raise RuntimeError("Verificação em banco temporário falhou: "+result.stderr[-6000:])
    for path in ("/health","/login","/cliente","/homologacao/promocoes","/openapi.json"):
        connection=http.client.HTTPConnection("127.0.0.1",port,timeout=5);connection.request("GET",path)
        response=connection.getresponse();response.read()
        if response.status!=200 or response.getheader("X-Ambiente")!=PURPOSE:raise RuntimeError("Endpoint real não respondeu: "+path)
        connection.close();print("HTTP200:",path,flush=True)
    print("Verificação executada em segundo banco temporário; cenários manuais preservados.",flush=True)


def main():
    parser=argparse.ArgumentParser(description="Controla somente a homologação Docker identificada de Promoções.")
    parser.add_argument("acao",choices=("iniciar","parar","status","verificar","logs"))
    args=parser.parse_args()
    if args.acao in ("iniciar","verificar"):
        raise RuntimeError("Plano separado substituído: seguir docs/PROMOCOES_ATIVACAO_8003.md. Apenas status/logs/parar permanecem disponíveis.")
    preflight()
    if args.acao=="iniciar":start()
    elif args.acao=="parar":
        if not owned("container",NAME):raise RuntimeError("Homologação não existe.")
        docker("stop","--time","15",NAME);print("Somente a homologação foi parada; seu volume foi preservado.")
    elif args.acao=="verificar":verify_running()
    elif args.acao=="logs":
        if not owned("container",NAME):raise RuntimeError("Homologação não existe.")
        result=docker("logs","--tail","35",NAME);print(result.stdout+result.stderr)
    else:
        if not owned("container",NAME):print("Homologação ainda não criada.");return
        print(docker("container","inspect",NAME,"--format","{{.Name}} | {{.State.Status}} | {{json .HostConfig.PortBindings}}").stdout)

if __name__=="__main__":
    try:main()
    except Exception as exc:
        print("ERRO:",exc,file=sys.stderr);raise SystemExit(1)
