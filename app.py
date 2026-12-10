import importlib
import os

from nucleo import app, init_db, ip_da_rede, VERSAO
from qrcodigo import QR

MODULOS = ["rotas_acesso", "rotas_agendamento", "rotas_odonto_materiais", "rotas_atendimento"]
for _m in MODULOS:
    try:
        importlib.import_module(_m)
    except ModuleNotFoundError as e:
        if e.name != _m:
            raise
        print(f"[ATLAS IF] Aviso: {_m}.py ainda não foi adicionado ao projeto.")


if __name__ == "__main__":
    init_db()
    porta = int(os.getenv("PORTA", 5000))
    if os.environ.get("WERKZEUG_RUN_MAIN") != "true":
        ip = ip_da_rede()
        print(f"\n  ATLAS IF {VERSAO} rodando a partir de: {os.path.dirname(os.path.abspath(__file__))}")
        print(f"   - Neste computador:  http://127.0.0.1:{porta}")
        url = os.getenv("URL_PUBLICA") or (f"http://{ip}:{porta}/" if ip else None)
        if ip:
            print(f"   - No celular (mesmo Wi-Fi):  http://{ip}:{porta}")
        if url:
            arquivo = os.path.join(os.path.dirname(os.path.abspath(__file__)), "QR_Code_ATLAS_IF.svg")
            try:
                with open(arquivo, "w", encoding="utf-8") as f:
                    f.write(QR(url).svg())
                print(f"   - QR Code para imprimir:     {arquivo}  ({url})\n")
            except OSError:
                pass
    
    app.run(host="0.0.0.0", port=porta, debug=True, use_debugger=False)