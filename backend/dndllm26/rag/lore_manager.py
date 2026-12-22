from copy import deepcopy
from pathlib import Path
from typing import Any

from dndllm26.rag.store import LORE_PACKS_DIR, rag_store

SCENARIOS: dict[str, dict[str, Any]] = {
    "medieval": {
        "id": "medieval",
        "featured": True,
        "name": "As Fronteiras de Valdris",
        "subtitle": "Fantasia Medieval Clássica",
        "description": (
            "Uma cidade fronteiriça erguida sobre o Portão Despedaçado e ruínas seladas dos "
            "Reis Antigos. Guildas rivais, magia arcana, masmorras e dragões aguardam."
        ),
        "theme": "medieval",
        "currency_label": "PO",
        "archetypes": [
            "Guerreiro",
            "Mago",
            "Clérigo",
            "Ladino",
            "Patrulheiro",
            "Paladino",
            "Bardo",
        ],
        "names_pool": [
            "Alaric",
            "Bryn",
            "Tharivol",
            "Lia",
            "Dorn",
            "Sariel",
            "Tordek",
            "Helena",
            "Garrick",
            "Isolda",
        ],
        "ancestries_pool": ["Humano", "Elfo", "Anão", "Halfling", "Meio-Elfo", "Meio-Orc"],
        "starter_items": [
            {
                "id": "med-pot",
                "name": "Poção de Cura Menor",
                "type": "consumable",
                "effect": "Cura 6 HP",
            },
            {
                "id": "med-swd",
                "name": "Espada Curta de Ferro",
                "type": "weapon",
                "effect": "Arma corpo a corpo confiável (1d6)",
            },
            {
                "id": "med-kit",
                "name": "Tocha e Corda de Cânhamo",
                "type": "utility",
                "effect": "Ilumina masmorras e auxilia em escaladas",
            },
        ],
        "quick_start_hero": {
            "name": "Alaric Montemor",
            "ancestry": "Humano",
            "character_class": "Patrulheiro",
            "backstory": (
                "Um batedor experiente das trilhas de Valdris que voltou para investigar por que "
                "os selos antigos do Portão Despedaçado estão falhando."
            ),
            "inventory": [
                {
                    "id": "med-qs-1",
                    "name": "Poção de Cura Menor",
                    "type": "consumable",
                    "effect": "Cura 6 HP",
                },
                {
                    "id": "med-qs-2",
                    "name": "Espada Curta de Ferro",
                    "type": "weapon",
                    "effect": "Arma corpo a corpo confiável (1d6)",
                },
                {
                    "id": "med-qs-3",
                    "name": "Tocha e Corda de Cânhamo",
                    "type": "utility",
                    "effect": "Ilumina masmorras e auxilia em escaladas",
                },
            ],
        },
        "tone_prompt": (
            "Você está mestrando no cenário de FANTASIA MEDIEVAL CLÁSSICA 'As Fronteiras de Valdris'. "
            "Use um tom aventuresco, tático e atmosférico, envolvendo tavernas, guildas, masmorras, "
            "ruínas rúnicas, magia arcana e ameaças clássicas. Utilize PO (peças de ouro) como moeda. "
            "Não introduza tecnologia moderna ou ficção científica."
        ),
        "opening_hook": (
            "A garoa fria escorre pelas pedras do Portão Despedaçado quando o sino da Estalagem do "
            "Javali de Cobre soa fora de hora. Um emissário da Guilda dos Cartógrafos se aproxima "
            "com um mapa rasgado e manchas de cinza fresca nas mangas: uma passagem inferior das "
            "Ruínas Seladas abriu sozinha durante a madrugada e a última patrulha não retornou. "
            "Guardas da Ordem da Chama Dourada fecham a praça com tochas acesas enquanto murmúrios "
            "crescem entre os moradores.\n\n"
            "Escolhas:\n"
            "1. Examinar o mapa rasgado do emissário da Guilda dos Cartógrafos.\n"
            "2. Aproximar-se dos guardas da Ordem da Chama Dourada junto ao Portão.\n"
            "3. Entrar no Javali de Cobre para ouvir boatos sobre a patrulha desaparecida."
        ),
    },
    "cyberpunk": {
        "id": "cyberpunk",
        "featured": True,
        "name": "Neo-Veridian 2099",
        "subtitle": "Distopia Cyberpunk Neon",
        "description": (
            "Chuva ácida, néon, megacorporações implacáveis e implantes cibernéticos ilegais. "
            "Sobreviva ao submundo digital e às ruas cromadas de Neo-Veridian."
        ),
        "theme": "cyberpunk",
        "currency_label": "Créditos (₡)",
        "archetypes": [
            "Netrunner",
            "Solo",
            "Técnico",
            "Fixer",
            "Nômade",
            "Médico de Rua",
        ],
        "names_pool": [
            "Kira",
            "Jaxon",
            "Vega",
            "Zero",
            "Nadia",
            "Sato",
            "Kael",
            "Rico",
            "Tessa",
            "Milo",
        ],
        "ancestries_pool": ["Humano", "Ciborgue", "Replicante", "Nômade Aumentado"],
        "starter_items": [
            {
                "id": "cp-stim",
                "name": "Estimulante Bio-Sintético",
                "type": "consumable",
                "effect": "Cura 6 HP",
            },
            {
                "id": "cp-gun",
                "name": "Pistola de Pulso Compacta",
                "type": "weapon",
                "effect": "Arma leve de curta distância (1d6)",
            },
            {
                "id": "cp-deck",
                "name": "Deck Neural Mk-II",
                "type": "utility",
                "effect": "Permite invasão de terminais e análise de ICE",
            },
        ],
        "quick_start_hero": {
            "name": 'Kira "Glitch" Vale',
            "ancestry": "Humana",
            "character_class": "Netrunner",
            "backstory": (
                "Ex-analista de segurança da Kurogane Corp que fugiu com um deck neural adulterado "
                "e agora vende invasões limpas no Subnível Zero para pagar suas dívidas."
            ),
            "inventory": [
                {
                    "id": "cp-qs-1",
                    "name": "Estimulante Bio-Sintético",
                    "type": "consumable",
                    "effect": "Cura 6 HP",
                },
                {
                    "id": "cp-qs-2",
                    "name": "Pistola de Pulso Compacta",
                    "type": "weapon",
                    "effect": "Arma leve de curta distância (1d6)",
                },
                {
                    "id": "cp-qs-3",
                    "name": "Deck Neural Mk-II",
                    "type": "utility",
                    "effect": "Permite invasão de terminais e análise de ICE",
                },
            ],
        },
        "tone_prompt": (
            "Você está mestrando no cenário de DISTOPIA CYBERPUNK NEON 'Neo-Veridian 2099'. "
            "Use tom noir urbano e tecnológico: chuva ácida, néon, megacorporações (Helion BioSys, "
            "Kurogane Corp), cromo, implantes, drones, netrunners, ICE e mercado negro. Utilize "
            "Créditos (₡) como moeda. É proibido usar elementos ou vocabulário de fantasia medieval."
        ),
        "opening_hook": (
            "O néon ciano reflete nas poças oleosas da entrada da Boate Pulso Ácido enquanto a chuva "
            "ácida chispa sobre sua jaqueta. Seu implante auditivo vibra com uma mensagem criptografada "
            "de um fixer da Avenida Cobalto: um mensageiro ferido acaba de se trancar nos fundos da "
            "lavanderia com um chip neural roubado da Helion BioSys — e drones de varredura já "
            "entraram no Setor Arcada 14.\n\n"
            "Escolhas:\n"
            "1. Entrar na Boate Pulso Ácido pelos fundos para alcançar o mensageiro primeiro.\n"
            "2. Conectar seu deck neural ao repetidor local para atrasar os drones.\n"
            "3. Responder ao fixer exigindo pagamento adiantado em Créditos (₡)."
        ),
    },
    "grimdark_fantasy": {
        "id": "grimdark_fantasy",
        "featured": True,
        "name": "Cinzas da Coroa Quebrada",
        "subtitle": "Grimdark Fantasy",
        "description": (
            "Um mundo brutal e moralmente cinzento marcado pela Peste Cinzenta, fogueiras da "
            "Inquisição de Ferro e cultos proibidos nas catacumbas de Cinzaval."
        ),
        "theme": "grimdark_fantasy",
        "currency_label": "Coroas de Ferro",
        "archetypes": [
            "Inquisidor",
            "Mercenário Quebrado",
            "Ocultista",
            "Flagelante",
            "Caçador de Bruxas",
            "Ladrão de Túmulos",
        ],
        "names_pool": [
            "Varek",
            "Morga",
            "Caim",
            "Sera",
            "Henrik",
            "Draven",
            "Oona",
            "Balthazar",
            "Yara",
            "Lukas",
        ],
        "ancestries_pool": ["Humano", "Pálido das Catacumbas", "Bastardo da Fronteira", "Sobrevivente da Peste"],
        "starter_items": [
            {
                "id": "gd-tonic",
                "name": "Tônico de Ervas Amargas",
                "type": "consumable",
                "effect": "Cura 5 HP",
            },
            {
                "id": "gd-xbow",
                "name": "Besta de Aço Negro",
                "type": "weapon",
                "effect": "Arma silenciosa de precisão (1d6)",
            },
            {
                "id": "gd-lamp",
                "name": "Lamparina de Óleo Sombrio",
                "type": "utility",
                "effect": "Revela passagens nas catacumbas sem fumaça densa",
            },
        ],
        "quick_start_hero": {
            "name": "Varek de Cinzaval",
            "ancestry": "Humano",
            "character_class": "Caçador de Bruxas",
            "backstory": (
                "Ex-batedor da Companhia do Corvo que abandonou o juramento após ver a Peste "
                "Cinzenta dizimar seu vilarejo e agora caça cultistas por Coroas de Ferro."
            ),
            "inventory": [
                {
                    "id": "gd-qs-1",
                    "name": "Tônico de Ervas Amargas",
                    "type": "consumable",
                    "effect": "Cura 5 HP",
                },
                {
                    "id": "gd-qs-2",
                    "name": "Besta de Aço Negro",
                    "type": "weapon",
                    "effect": "Arma silenciosa de precisão (1d6)",
                },
                {
                    "id": "gd-qs-3",
                    "name": "Lamparina de Óleo Sombrio",
                    "type": "utility",
                    "effect": "Revela passagens nas catacumbas sem fumaça densa",
                },
            ],
        },
        "tone_prompt": (
            "Você está mestrando no cenário de GRIMDARK FANTASY 'Cinzas da Coroa Quebrada'. "
            "Mantenha um tom cru, sombrio, sujo e moralmente ambíguo: lama, chuva fria, fogueiras, "
            "Peste Cinzenta, Inquisição de Ferro e vitórias que sempre cobram um preço. Utilize "
            "Coroas de Ferro como moeda. Evite heroísmo leve ou tom infantil."
        ),
        "opening_hook": (
            "A fumaça úmida do Pátio das Fogueiras impregna sua capa quando o sineiro da Estalagem "
            "da Gralha Morta tranca a porta pela metade. Três covas recém-abertas nos fundos da "
            "catedral foram violadas durante a noite, e um enviado mascarado da Inquisição de Ferro "
            "oferece vinte Coroas de Ferro a quem trouxer o ladrão de cadáveres antes do amanhecer — "
            "vivo ou reduzido a cinzas.\n\n"
            "Escolhas:\n"
            "1. Aceitar o selo de chumbo da Inquisição e examinar as covas violadas.\n"
            "2. Interrogar em silêncio o coveiro embriagado no canto da Gralha Morta.\n"
            "3. Seguir as pegadas de lama que descem rumo às Catacumbas do Osso Frio."
        ),
    },
    "grimdark_scifi": {
        "id": "grimdark_scifi",
        "featured": False,
        "name": "Aegis-9: Deriva no Vazio",
        "subtitle": "Grimdark Sci-Fi",
        "description": (
            "O ano é 4192. A humanidade vaga à deriva na nave-arca degradada Aegis-9 sob a ameaça "
            "de oxigênio escasso, radiação, IAs rebeldes e ciborgues corrompidos."
        ),
        "theme": "grimdark_scifi",
        "currency_label": "Créditos de Bordo",
        "archetypes": [
            "Engenheiro de Casco",
            "Fuzileiro Naval",
            "Tecno-Sacerdote",
            "Cirurgião Cibernético",
            "Contrabandista",
        ],
        "names_pool": [
            "Rhea",
            "Voss",
            "Kaelen",
            "Marek",
            "Nox",
            "Talia",
            "Corvus",
            "Sable",
            "Iago",
            "Orin",
        ],
        "ancestries_pool": ["Humano de Bordo", "Ciborgue Operário", "Clone de Manutenção", "Nascido no Vácuo"],
        "starter_items": [
            {
                "id": "sf-medigel",
                "name": "Kit Medigel de Emergência",
                "type": "consumable",
                "effect": "Cura 6 HP",
            },
            {
                "id": "sf-cutter",
                "name": "Cortador de Plasma",
                "type": "weapon",
                "effect": "Ferramenta industrial letal a curto alcance (1d6)",
            },
            {
                "id": "sf-dos",
                "name": "Dosímetro de Radiação",
                "type": "utility",
                "effect": "Detecta vazamentos tóxicos e picos de energia",
            },
        ],
        "quick_start_hero": {
            "name": "Rhea Vex",
            "ancestry": "Humana de Bordo",
            "character_class": "Engenheira de Casco",
            "backstory": (
                "Sobrevivente da última despressurização no Setor 7 que conhece os dutos escuros "
                "da Aegis-9 melhor do que os próprios mapas do Diretório."
            ),
            "inventory": [
                {
                    "id": "sf-qs-1",
                    "name": "Kit Medigel de Emergência",
                    "type": "consumable",
                    "effect": "Cura 6 HP",
                },
                {
                    "id": "sf-qs-2",
                    "name": "Cortador de Plasma",
                    "type": "weapon",
                    "effect": "Ferramenta industrial letal a curto alcance (1d6)",
                },
                {
                    "id": "sf-qs-3",
                    "name": "Dosímetro de Radiação",
                    "type": "utility",
                    "effect": "Detecta vazamentos tóxicos e picos de energia",
                },
            ],
        },
        "tone_prompt": (
            "Você está mestrando no cenário de FICÇÃO CIENTÍFICA SOMBRIA (Grimdark Sci-Fi) a bordo "
            "da nave-arca Aegis-9 no ano 4192. Use tom frio, claustrofóbico e tecnologicamente "
            "degradado: escassez de oxigênio, radiação, ferrugem, IAs rebeldes (Núcleo Vesper) e "
            "ciborgues corrompidos. Utilize Créditos de Bordo como moeda. Não use fantasia medieval."
        ),
        "opening_hook": (
            "As luzes âmbar do Deck de Carga 04 piscam duas vezes e o alerta de despressurização "
            "ressoa pelos dutos enferrujados. Seu dosímetro começa a estalar em intervalos curtos "
            "enquanto uma comporta selada para os Dutos Inferiores do Setor 7 exibe a marca vermelha "
            "do Núcleo Vesper. Um tecno-sacerdote ferido implora ajuda antes que o Diretório corte o "
            "oxigênio de todo o setor.\n\n"
            "Escolhas:\n"
            "1. Usar o cortador de plasma para travar a comporta do Setor 7.\n"
            "2. Prestar socorro ao tecno-sacerdote e extrair os códigos do reator.\n"
            "3. Consultar o dosímetro e buscar uma rota alternativa pelos dutos superiores."
        ),
    },
    "historico_brasil": {
        "id": "historico_brasil",
        "featured": False,
        "name": "Vila Rica 1789",
        "subtitle": "Brasil Colonial",
        "description": (
            "O ano é 1789, em Vila Rica (Ouro Preto). Conspirações da Inconfidência Mineira contra "
            "a Coroa Portuguesa sob a ameaça iminente da Derrama."
        ),
        "theme": "historico_brasil",
        "currency_label": "Réis",
        "archetypes": [
            "Alferes",
            "Boticário",
            "Tropeiro",
            "Escrevente Inconfidente",
            "Garimpeiro",
            "Poeta Conspirador",
        ],
        "names_pool": [
            "Tomás",
            "Joaquim",
            "Cláudio",
            "Inácio",
            "Maria",
            "Beatriz",
            "Antônio",
            "Francisco",
            "Bárbara",
            "Vicente",
        ],
        "ancestries_pool": ["Colonial Mineiro", "Paulista", "Luso-Brasileiro", "Sertanista"],
        "starter_items": [
            {
                "id": "br-quina",
                "name": "Infusão de Quina do Mato",
                "type": "consumable",
                "effect": "Cura 5 HP",
            },
            {
                "id": "br-pistol",
                "name": "Pistola de Pederneira",
                "type": "weapon",
                "effect": "Arma de pólvora de tiro único (1d6)",
            },
            {
                "id": "br-letter",
                "name": "Carta Cifrada",
                "type": "utility",
                "effect": "Correspondência selada com instruções secretas",
            },
        ],
        "quick_start_hero": {
            "name": "Tomás de Albuquerque",
            "ancestry": "Colonial Mineiro",
            "character_class": "Escrevente Inconfidente",
            "backstory": (
                "Um letrado discreto da Casa dos Contos que copia registros oficiais de dia e "
                "repassa recados cifrados contra a Derrama sob a neblina noturna."
            ),
            "inventory": [
                {
                    "id": "br-qs-1",
                    "name": "Infusão de Quina do Mato",
                    "type": "consumable",
                    "effect": "Cura 5 HP",
                },
                {
                    "id": "br-qs-2",
                    "name": "Pistola de Pederneira",
                    "type": "weapon",
                    "effect": "Arma de pólvora de tiro único (1d6)",
                },
                {
                    "id": "br-qs-3",
                    "name": "Carta Cifrada",
                    "type": "utility",
                    "effect": "Correspondência selada com instruções secretas",
                },
            ],
        },
        "tone_prompt": (
            "Você está mestrando no cenário HISTÓRICO REALISTA DO BRASIL COLONIAL em Vila Rica, 1789 "
            "(Inconfidência Mineira). Use vocabulário formal e vívido de época colonial, abordando "
            "ladeiras de pedra, tavernas, boticas, Dragões da Rainha, Derrama, cartas cifradas e "
            "conspiradores. Utilize Réis como moeda. É proibido usar magia, monstros ou ficção científica."
        ),
        "opening_hook": (
            "A neblina desce sobre a Ladeira do Carmo enquanto o trotar dos Dragões da Rainha ecoa "
            "nas pedras molhadas abaixo do chafariz. No fundo da Botica do Largo de São José, um "
            "tropeiro exausto desliza sobre o balcão uma lista dobrada de nomes e avisa em voz baixa "
            "que o decreto da Derrama pode ser lido antes do domingo. Na porta da rua, duas sombras "
            "de casaca observam atentamente quem entra e sai.\n\n"
            "Escolhas:\n"
            "1. Recolher a lista e sair pelos fundos rumo à Taverna do Beco das Pedras.\n"
            "2. Pedir ao boticário que distraia os vigias enquanto observa quem são as sombras.\n"
            "3. Conferir a caligrafia da lista à luz do lampião para identificar o remetente."
        ),
    },
}

# Alias de compatibilidade até a unificação completa na Fase 3.
LORE_PACKS = SCENARIOS


def get_scenario_lore_files(scenario_id: str) -> list[Path]:
    if scenario_id not in SCENARIOS:
        return []
    dir_path = LORE_PACKS_DIR / scenario_id
    if not dir_path.exists():
        return []
    return sorted([*dir_path.glob("*.txt"), *dir_path.glob("*.md")], key=lambda p: p.name)


def _public_scenario_payload(scenario: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": scenario["id"],
        "featured": bool(scenario["featured"]),
        "name": scenario["name"],
        "subtitle": scenario["subtitle"],
        "description": scenario["description"],
        "theme": scenario["theme"],
        "currency_label": scenario["currency_label"],
        "archetypes": list(scenario["archetypes"]),
        "starter_items": deepcopy(scenario["starter_items"]),
        "quick_start_hero": deepcopy(scenario["quick_start_hero"]),
        "opening_hook": scenario["opening_hook"],
    }


def get_scenarios() -> list[dict[str, Any]]:
    ordered = sorted(SCENARIOS.values(), key=lambda s: (not bool(s["featured"]),))
    return [_public_scenario_payload(scenario) for scenario in ordered]


def get_scenario(scenario_id: str) -> dict[str, Any] | None:
    scenario = SCENARIOS.get(scenario_id)
    if not scenario:
        return None
    return _public_scenario_payload(scenario)


def get_lore_packs() -> list[dict[str, Any]]:
    ordered = sorted(SCENARIOS.values(), key=lambda s: (not bool(s["featured"]),))
    return [
        {
            "id": pack["id"],
            "name": pack["name"],
            "subtitle": pack["subtitle"],
            "description": pack["description"],
            "featured": bool(pack["featured"]),
            "theme": pack["theme"],
            "currency_label": pack["currency_label"],
        }
        for pack in ordered
    ]


async def ensure_lore_pack_indexed(lore_pack_id: str) -> str:
    if lore_pack_id not in SCENARIOS:
        return "lexical_fallback"

    if rag_store.has_scenario_chunks(lore_pack_id):
        return "vector"

    files = get_scenario_lore_files(lore_pack_id)
    if not files:
        return "lexical_fallback"

    indexed_vector = False
    for path in files:
        _, mode_status = await rag_store.index_document_with_mode(
            path,
            document_id=-99,
            scenario_id=lore_pack_id,
        )
        if mode_status == "ready":
            indexed_vector = True
        else:
            return "lexical_fallback"

    return "vector" if indexed_vector else "lexical_fallback"
