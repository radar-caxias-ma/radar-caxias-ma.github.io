import json
import os
import re
import time
from datetime import datetime
from urllib.parse import urljoin, urlparse
import requests
from bs4 import BeautifulSoup

BASE_URL = "https://cmcaxias.ma.gov.br"
PARLAMENTARES_URL = f"{BASE_URL}/parlamentares"
MATERIAS_URL = f"{BASE_URL}/materias"
FOTOS_DIR = "fotos"

HEADERS = {
    "User-Agent": "RadarCaxiasMABot/1.0 (Portal Independente de Transparencia Legislativa)"
}

# Composição oficial dos 19 vereadores de Caxias-MA (Legislatura 2025-2028)
VEREADORES_OFICIAIS = [
    {"id": "ricardo-rodrigues", "nome": "Ricardo Rodrigues", "cargo": "Presidente da Câmara", "aliases": ["RICARDO RODRIGUES"]},
    {"id": "mario-assuncao", "nome": "Mário Assunção", "cargo": "Vereador", "aliases": ["MÁRIO ASSUNÇÃO", "MARIO ASSUNCAO"]},
    {"id": "ximenes", "nome": "Ximenes", "cargo": "Vereador", "aliases": ["XIMENES"]},
    {"id": "wesley-coutinho", "nome": "Wesley Coutinho", "cargo": "Vereador", "aliases": ["WESLEY COUTINHO", "JOSE WESLEY"]},
    {"id": "vinicius-saba", "nome": "Vinícius Sabá", "cargo": "Vereador", "aliases": ["VINÍCIUS SABÁ", "VINICIUS SABA"]},
    {"id": "daniel-barros", "nome": "Daniel Barros", "cargo": "Vereador", "aliases": ["DANIEL BARROS", "DANIEL PEREIRA BARROS"]},
    {"id": "durval-junior", "nome": "Durval Júnior", "cargo": "Vereador", "aliases": ["DURVAL JÚNIOR", "DURVAL JUNIOR"]},
    {"id": "gentil-oliveira", "nome": "Gentil Oliveira", "cargo": "Vereador", "aliases": ["GENTIL OLIVEIRA"]},
    {"id": "fause-simao", "nome": "Fause Simão", "cargo": "Vereador", "aliases": ["FAUSE SIMÃO", "FAUSE SIMAO"]},
    {"id": "catule", "nome": "Catulé", "cargo": "Vereador", "aliases": ["CATULÉ", "CATULE"]},
    {"id": "sansao-pinheiro", "nome": "Sansão Pinheiro", "cargo": "Vereador", "aliases": ["SANSÃO PINHEIRO", "SANSAO PINHEIRO"]},
    {"id": "thyago-vilanova", "nome": "Thyago Vilanova", "cargo": "Vereador", "aliases": ["THYAGO VILANOVA"]},
    {"id": "luis-fernando", "nome": "Luís Fernando", "cargo": "Vereador", "aliases": ["LUÍS FERNANDO", "LUIS FERNANDO"]},
    {"id": "eugenio-freitas", "nome": "Dr. Eugênio Freitas", "cargo": "Vereador", "aliases": ["EUGÊNIO FREITAS", "EUGENIO FREITAS"]},
    {"id": "irma-nelzir", "nome": "Irmã Nelzir", "cargo": "Vereadora", "aliases": ["IRMÃ NELZIR", "IRMA NELZIR", "NELZIR OLIVEIRA"]},
    {"id": "gil-ricardo", "nome": "Gil Ricardo", "cargo": "Vereador", "aliases": ["GIL RICARDO"]},
    {"id": "leo-barata", "nome": "Léo Barata", "cargo": "Vereador", "aliases": ["LÉO BARATA", "LEO BARATA", "SANDRO LEONARDO"]},
    {"id": "sebastiao-oliveira", "nome": "Sebastião Oliveira", "cargo": "Vereador", "aliases": ["SEBASTIÃO OLIVEIRA", "SEBASTIAO OLIVEIRA"]},
    {"id": "fernando-amorim", "nome": "Fernando Amorim", "cargo": "Vereador", "aliases": ["FERNANDO AMORIM", "EDIVAL DO BREJINHO"]}
]

BAIRROS_CAXIAS = [
    "Centro", "Volta Redonda", "Seriema", "Trizidela", "Ponte",
    "Campo de Belém", "Cangalheiro", "Bacuri", "Salobro", "Pirajá",
    "Caldeirões", "Vila Lobão", "Nova Caxias", "Refinaria", "Castelo Branco",
    "Dinir Silva", "Vila Arias", "Itapecuruzinho", "Cohab", "Baixinha"
]

CATEGORIAS_KEYWORDS = {
    "Asfalto e buracos": ["asfalto", "pavimentação", "tapa-buraco", "buraco", "calçamento", "bloquete", "piçarra"],
    "Limpeza e poda": ["limpeza", "poda", "capina", "entulho", "lixo", "galeria", "roço"],
    "Iluminação pública": ["iluminação", "lâmpada", "poste", "luminária", "braço de luz", "escuro"],
    "Trânsito": ["trânsito", "lombada", "quebra-molas", "sinalização", "semáforo", "faixa de pedestre"],
    "Água e esgoto": ["água", "esgoto", "saneamento", "bueiro", "drenagem", "alagamento", "poço"],
    "Saúde": ["saúde", "ubs", "posto de saúde", "ambulância", "médico", "medicamento", "upa", "hospital"]
}


def baixar_imagem_local(v_id: str, url_img: str) -> str:
    os.makedirs(FOTOS_DIR, exist_ok=True)
    try:
        resp = requests.get(url_img, headers=HEADERS, timeout=15)
        resp.raise_for_status()
        ext = os.path.splitext(urlparse(url_img).path)[1].lower()
        if ext not in [".jpg", ".jpeg", ".png", ".webp"]:
            ext = ".jpg"
        caminho_relativo = f"{FOTOS_DIR}/{v_id}{ext}"
        with open(caminho_relativo, "wb") as f:
            f.write(resp.content)
        return caminho_relativo
    except Exception as e:
        print(f"[AVISO] Falha ao baixar foto local de {v_id}: {e}")
        return url_img


def mapear_parlamentares_caxias() -> tuple[dict, dict]:
    """Acessa /parlamentares e coleta o link individual e a foto de cada vereador."""
    links = {}
    fotos = {}
    try:
        resp = requests.get(PARLAMENTARES_URL, headers=HEADERS, timeout=15)
        soup = BeautifulSoup(resp.text, "html.parser")

        for a in soup.find_all("a", href=True):
            href = urljoin(BASE_URL, a["href"])
            if "/parlamentares/" not in href:
                continue

            bloco = a.parent or a
            texto_bloco = bloco.get_text(" ", strip=True).upper()

            for v in VEREADORES_OFICIAIS:
                if any(alias in texto_bloco for alias in v["aliases"]):
                    links[v["id"]] = href
                    img = bloco.find("img", src=True) or a.find("img", src=True)
                    if img and not fotos.get(v["id"]):
                        src = urljoin(BASE_URL, img["src"])
                        if not any(x in src.lower() for x in ["logo", "icon", "banner"]):
                            fotos[v["id"]] = baixar_imagem_local(v["id"], src)
    except Exception as e:
        print(f"[AVISO] Erro ao ler /parlamentares: {e}")

    return links, fotos


def classificar_tipo_proposicao(texto: str) -> str:
    t = texto.lower()
    if any(p in t for p in ["moção", "título de cidadão", "comenda", "parabeniza", "aplauso", "pesar"]):
        return "homenagem"
    if any(p in t for p in ["projeto de lei", "pl ", "institui", "dispõe sobre", "obriga", "decreto legislativo"]):
        return "lei"
    if any(p in t for p in ["requerimento", "solicita informações", "convocação", "prestação de contas"]):
        return "cobranca"
    if any(p in t for p in ["indicação", "projeto de indicação", "indica ao poder executivo", "solicita ao prefeito"]):
        return "bairro"
    return "outros"


def detectar_tema(texto: str) -> str:
    t = texto.lower()
    for tema, palavras in CATEGORIAS_KEYWORDS.items():
        if any(p in t for p in palavras):
            return tema
    return "Infraestrutura e Serviços"


def detectar_bairro(texto: str) -> str:
    for bairro in BAIRROS_CAXIAS:
        if re.search(rf"\b{re.escape(bairro)}\b", texto, re.IGNORECASE):
            return bairro
    return "Geral / Zona Rural"


def detectar_autor(texto: str) -> str:
    t_upper = texto.upper()
    if "EXECUTIVO" in t_upper or "PREFEITO" in t_upper:
        return "Poder Executivo"
    for v in VEREADORES_OFICIAIS:
        for alias in v["aliases"]:
            if alias in t_upper:
                return v["nome"]
    return "Mesa Diretora / Coletivo"


def coletar_materias_caxias(max_paginas: int = 8) -> list:
    """Varre as primeiras páginas de /materias no portal da Câmara de Caxias."""
    itens = []
    urls_vistas = set()

    for pag in range(1, max_paginas + 1):
        url_pag = f"{MATERIAS_URL}?pagina={pag}"
        try:
            resp = requests.get(url_pag, headers=HEADERS, timeout=15)
            soup = BeautifulSoup(resp.text, "html.parser")

            blocos = soup.find_all(["tr", "article", "div"], class_=re.compile(r"(card|item|materia|list|row)", re.I))
            if not blocos:
                blocos = soup.find_all("tr")

            for b in blocos:
                link_materia = b.find("a", href=re.compile(r"/materias/\d+"))
                if not link_materia:
                    continue

                href = urljoin(BASE_URL, link_materia["href"])
                if href in urls_vistas:
                    continue
                urls_vistas.add(href)

                texto_completo = b.get_text(" ", strip=True)
                if len(texto_completo) < 15:
                    continue

                data_match = re.search(r"\b\d{2}/\d{2}/\d{4}\b", texto_completo)
                data_str = data_match.group(0) if data_match else datetime.now().strftime("%d/%m/%Y")

                titulo_limpo = re.sub(r"\s+", " ", texto_completo).strip()
                if len(titulo_limpo) > 260:
                    titulo_limpo = titulo_limpo[:257] + "..."

                itens.append({
                    "titulo": titulo_limpo,
                    "data": data_str,
                    "autor": detectar_autor(texto_completo),
                    "tipo": classificar_tipo_proposicao(texto_completo),
                    "tema": detectar_tema(texto_completo),
                    "bairro": detectar_bairro(texto_completo),
                    "url_oficial": href
                })

            time.sleep(0.4)
        except Exception as e:
            print(f"[AVISO] Erro ao ler página {pag} de matérias: {e}")

    return itens


def executar_coleta():
    print("Iniciando coleta de dados da Câmara Municipal de Caxias-MA...")
    os.makedirs(FOTOS_DIR, exist_ok=True)
    gitkeep_path = os.path.join(FOTOS_DIR, ".gitkeep")
    if not os.path.exists(gitkeep_path):
        open(gitkeep_path, "a").close()

    links_vereadores, fotos_vereadores = mapear_parlamentares_caxias()
    print(f"Perfis mapeados: {len(links_vereadores)} | Fotos salvas: {len(fotos_vereadores)}")

    propostas_coletadas = coletar_materias_caxias(max_paginas=8)

    vereadores_enriquecidos = []
    for v in VEREADORES_OFICIAIS:
        item = dict(v)
        item["foto"] = fotos_vereadores.get(v["id"], "")
        item["url_oficial"] = links_vereadores.get(v["id"], PARLAMENTARES_URL)
        vereadores_enriquecidos.append(item)

    resultado = {
        "ultima_atualizacao": datetime.now().strftime("%d/%m/%Y às %H:%M"),
        "fonte": BASE_URL,
        "vereadores": vereadores_enriquecidos,
        "total_propostas": len(propostas_coletadas),
        "propostas": propostas_coletadas
    }

    with open("dados.json", "w", encoding="utf-8") as f:
        json.dump(resultado, f, ensure_ascii=False, indent=2)

    print(f"Coleta concluída! {len(propostas_coletadas)} registros salvos em dados.json.")


if __name__ == "__main__":
    executar_coleta()
