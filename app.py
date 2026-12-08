
from flask import Flask, render_template, request, jsonify
from collections import deque
from threading import Lock
import uuid
import time
import re
import unicodedata

app = Flask(__name__)

fila = deque()
conversas = {}
usuarios = {}
bloqueio = Lock()


def normalizar(texto):
    texto = unicodedata.normalize("NFD", texto.lower())
    texto = "".join(
        caractere for caractere in texto
        if unicodedata.category(caractere) != "Mn"
    )
    return texto


PALAVRAS_OFENSIVAS = {
    # Ofensas comuns
    "idiota",
    "imbecil",
    "retardado",
    "babaca",
    "otario",
    "otária",
    "vagabundo",
    "vagabunda",
    "inutil",
    "inútil",
    "burro",
    "burra",
    "desgracado",
    "desgracada",
    "filho da puta",
    "filha da puta",
    "puta",
    "puto",
    "arrombado",
    "arrombada",
    "merda",
    "bosta",
    "lixo",
    "nojento",
    "nojenta",
    "escroto",
    "escrota",
    "canalha",
    "verme",
    "cretino",
    "cretina",
    "estupido",
    "estupida",
    "estúpido",
    "estúpida",
    "babaca",
    "palhaco",
    "palhaca",
    "fdp",
    "pnc",
    "corno",
    "corna",
    "maldito",
    "maldita",
    "desgraça",
    "cacete",
    "caralho",
    "porra",
    "foda",
    "fudido",
    "fudida",
    "fodido",
    "fodida",
    "vai se ferrar",
    "vai tomar no cu",
    "vai se foder",
    "vai pra merda",
    "cuzao",
    "cuzona",
    "babaca",
    "trouxa",
    "idiota completo",
    "sem vergonha",

    # Variações com números e símbolos
    "1d10t4",
    "1d10t@",
    "1mb3c1l",
    "b4b4c4",
    "b4b4c@",
    "0t4r10",
    "0t4r14",
    "v4g4bund0",
    "v4g4bund@",
    "1nút1l",
    "1nut1l",
    "burr0",
    "burr@",
    "d3sgr4ç4d0",
    "d3sgr4c4d0",
    "f1lh0 d4 put4",
    "f1lh0 d4 pvt4",
    "pvt4",
    "p*t4",
    "p#t@",
    "4rr0mb4d0",
    "4rr0mb4d@",
    "m3rd4",
    "b0st4",
    "l1x0",
    "n0j3nt0",
    "3scr0t0",
    "fdp",
    "f.d.p",
    "f_d_p",
    "f@d@p",
    "c4r4lh0",
    "c4r@lh0",
    "p0rr4",
    "p0rr@",
    "c4c3t3",
    "v41 s3 f0d3r",
    "v41 t0m4r n0 c4",
    "v41 pr4 m3rd4",
    "f0d1d0",
    "fud1d0",
    "cuz40",
    "cuz@0",
    "cu#40",
}

def mensagem_ofensiva(texto):
    texto = normalizar(texto)

    for palavra in PALAVRAS_OFENSIVAS:
        padrao = r"(?<!\w)" + re.escape(palavra) + r"(?!\w)"

        if re.search(padrao, texto):
            return True

    return False


def detectar_risco(texto):
    texto = normalizar(texto)

    expressoes_de_risco = [
        r"\bquero me matar\b",
        r"\bvou me matar\b",
        r"\bpenso em me matar\b",
        r"\bpensando em me matar\b",
        r"\bquero morrer\b",
        r"\bnao quero mais viver\b",
        r"\bnao quero viver\b",
        r"\btirar minha vida\b",
        r"\bacabar com minha vida\b",
        r"\bquero me suicidar\b",
        r"\bpenso em suicidio\b",
        r"\bpensando em suicidio\b",
        r"\bquero me machucar\b",
        r"\bquero me cortar\b"
    ]

    return any(
        re.search(expressao, texto)
        for expressao in expressoes_de_risco
    )


@app.route("/")
def inicio():
    return "Servidor do chat AMII funcionando!"


@app.route("/chat")
def chat():
    return render_template("chat.html")


@app.route("/entrar", methods=["POST"])
def entrar():
    usuario = str(uuid.uuid4())

    with bloqueio:
        parceiro = None

        while fila:
            candidato = fila.popleft()

            if candidato in usuarios and usuarios[candidato] is None:
                parceiro = candidato
                break

        if parceiro:
            conversa_id = str(uuid.uuid4())

            conversas[conversa_id] = {
                "usuarios": [usuario, parceiro],
                "mensagens": [],
                "ativa": True
            }

            usuarios[usuario] = conversa_id
            usuarios[parceiro] = conversa_id

            return jsonify({
                "usuario": usuario,
                "conversa": conversa_id,
                "status": "conectado"
            })

        usuarios[usuario] = None
        fila.append(usuario)

    return jsonify({
        "usuario": usuario,
        "status": "aguardando"
    })


@app.route("/status/<usuario>")
def status(usuario):
    with bloqueio:
        if usuario not in usuarios:
            return jsonify({"status": "encerrado"})

        conversa_id = usuarios[usuario]

        if conversa_id and conversa_id in conversas:
            if conversas[conversa_id]["ativa"]:
                return jsonify({
                    "status": "conectado",
                    "conversa": conversa_id
                })

        return jsonify({"status": "aguardando"})


@app.route("/mensagens/<conversa_id>")
def obter_mensagens(conversa_id):
    usuario = request.args.get("usuario")

    with bloqueio:
        conversa = conversas.get(conversa_id)

        if not conversa or not conversa["ativa"]:
            return jsonify({"erro": "Conversa encerrada"}), 404

        if usuario not in conversa["usuarios"]:
            return jsonify({"erro": "Acesso não permitido"}), 403

        return jsonify(conversa["mensagens"])


@app.route("/enviar", methods=["POST"])
def enviar():
    dados = request.get_json() or {}

    usuario = dados.get("usuario")
    conversa_id = dados.get("conversa")
    texto = dados.get("mensagem", "").strip()

    if not texto or len(texto) > 2000:
        return jsonify({"erro": "Mensagem inválida"}), 400

    risco = detectar_risco(texto)

    if mensagem_ofensiva(texto) and not risco:
        return jsonify({
            "erro": "Essa mensagem contém palavras ofensivas. Tente reformulá-la com respeito."
        }), 400

    with bloqueio:
        conversa = conversas.get(conversa_id)

        if not conversa or not conversa["ativa"]:
            return jsonify({"erro": "Conversa encerrada"}), 404

        if usuario not in conversa["usuarios"]:
            return jsonify({"erro": "Acesso não permitido"}), 403

        conversa["mensagens"].append({
            "usuario": usuario,
            "mensagem": texto,
            "horario": time.strftime("%H:%M"),
            "alerta_risco": risco
        })

    return jsonify({
        "sucesso": True,
        "alerta_risco": risco
    })


@app.route("/sair", methods=["POST"])
def sair():
    dados = request.get_json() or {}
    usuario = dados.get("usuario")

    if not usuario:
        return jsonify({"erro": "Usuário inválido"}), 400

    with bloqueio:
        if usuario in fila:
            fila.remove(usuario)

        conversa_id = usuarios.get(usuario)

        if conversa_id and conversa_id in conversas:
            conversas[conversa_id]["ativa"] = False

            for participante in conversas[conversa_id]["usuarios"]:
                usuarios.pop(participante, None)
        else:
            usuarios.pop(usuario, None)

    return jsonify({"sucesso": True})


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)

@app.route("/chat")
def chat():
    return render_template("chat.html")