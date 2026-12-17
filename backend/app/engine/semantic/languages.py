"""Words of the languages a resume may be written in: section headings, and telling which language a text is in.
Dates and years are in dates.py."""

import re
import unicodedata

from app.engine.semantic.dates import fold

# Resume headings other than the plain English ones, by section: de, fr, es, pt, nl, it, ja, zh, ar.
_HEADINGS = {
    "summary": """personal statement|career summary
        profil|kurzprofil|über mich|zusammenfassung|berufliches profil|persönliches profil
        profil professionnel|résumé|à propos|à propos de moi|objectif|objectif professionnel
        perfil|perfil profesional|resumen|resumen profesional|sobre mí|extracto|objetivo|objetivo profesional
        resumo|resumo profissional|perfil profissional|sobre mim|objetivo profissional
        profiel|samenvatting|over mij|persoonlijk profiel
        profilo|profilo professionale|profilo personale|sommario|chi sono|obiettivo professionale
        職務要約|自己pr|自己紹介|概要|要約|个人简介|個人簡介|自我评价|自我評價|个人总结|个人概述
        الملخص|ملخص|نبذة عني|الملخص المهني|نبذة مختصرة|الهدف الوظيفي""",
    "experience": """berufserfahrung|beruflicher werdegang|berufspraxis|werdegang|praktische erfahrung|arbeitserfahrung|
        berufliche erfahrung|erfahrung|beruflicher hintergrund|praktika
        expérience|expériences|expérience professionnelle|expériences professionnelles|parcours professionnel|stages
        experiencia|experiencia laboral|experiencia profesional|experiencia de trabajo|trayectoria profesional|
        historial laboral|trayectoria laboral|prácticas
        experiência|experiências|experiência profissional|experiências profissionais|histórico profissional|estágios|
        trajetória profissional
        ervaring|werkervaring|arbeidsverleden|loopbaan|professionele ervaring|stages
        esperienza|esperienze|esperienza lavorativa|esperienze lavorative|esperienza professionale|
        esperienze professionali|tirocini
        職務経歴|職歴|職務経験|実務経験|業務経験|経歴|工作经历|工作經歷|工作经验|工作經驗|职业经历|实习经历|實習經歷
        الخبرة|الخبرات|الخبرة العملية|الخبرات العملية|الخبرة المهنية|الخبرات المهنية|الخبرة الوظيفية|خبرات العمل""",
    "projects": """projekte|projekterfahrung|projets|projets personnels|proyectos|proyectos personales|projetos|
        projetos pessoais|projecten|progetti|progetti personali
        プロジェクト|プロジェクト経験|项目经验|項目經驗|项目经历|專案經驗
        المشاريع|مشاريع""",
    "education": """ausbildung|bildung|studium|bildungsweg|schulbildung|akademische ausbildung|hochschulbildung|
        bildungsabschlüsse|schulische ausbildung|berufsausbildung|aus- und weiterbildung
        formation|formations|diplômes|études|formation académique|parcours académique|cursus
        formación|formación académica|educación|estudios|formación profesional|titulación
        formação|formação acadêmica|educação|escolaridade|formação académica
        opleiding|opleidingen|onderwijs|opleiding en training|studie
        istruzione|formazione|istruzione e formazione|formazione accademica|studi|titoli di studio
        学歴|学歴・職歴|教育背景|教育经历|教育經歷|学历|學歷
        التعليم|المؤهلات العلمية|المؤهلات|المؤهل العلمي|المؤهلات الأكاديمية|الخلفية التعليمية""",
    "skills": """kenntnisse|fähigkeiten|it-kenntnisse|edv-kenntnisse|fachkenntnisse|kompetenzen|technische kenntnisse|
        technische fähigkeiten|kernkompetenzen|qualifikationen|besondere kenntnisse
        compétences|compétences techniques|compétences clés|compétences professionnelles|compétences informatiques|
        savoir-faire
        habilidades|competencias|aptitudes|habilidades técnicas|conocimientos|competencias técnicas|
        conocimientos técnicos|conocimientos informáticos
        competências|habilidades e competências|competências técnicas|conhecimentos|conhecimentos técnicos
        vaardigheden|competenties|technische vaardigheden|kennis
        competenze|competenze tecniche|capacità|abilità|conoscenze|competenze informatiche|competenze professionali
        スキル|技術スキル|保有スキル|活かせる経験・知識・技術|技能|专业技能|專業技能|职业技能
        المهارات|مهارات|المهارات التقنية|المهارات الفنية|المهارات المهنية""",
    "certifications": """zertifikate|zertifizierungen|weiterbildung|weiterbildungen|certificats|certifications|
        certificaciones|cursos|certificados|certificações|cursos e certificações|certificaten|cursussen|
        certificazioni|corsi|資格|免許・資格|資格・免許|保有資格|证书|證書|资格证书
        الشهادات|الدورات التدريبية|الدورات|شهادات""",
    "languages": """sprachen|sprachkenntnisse|langues|idiomas|línguas|talen|talenkennis|lingue|語学|語学力|
        语言|语言能力|語言能力|اللغات""",
    "achievements": """auszeichnungen|erfolge|distinctions|récompenses|réalisations|logros|premios|reconocimientos|
        conquistas|prêmios|prestaties|prijzen|premi|riconoscimenti|受賞歴|获奖经历|獲獎經歷|荣誉奖项|الإنجازات|الجوائز""",
    "other": """interessen|hobbys|hobbies|persönliche daten|referenzen|kontakt|ehrenamt|
        centres d'intérêt|loisirs|références|informations personnelles|bénévolat
        intereses|referencias|datos personales|información personal|información adicional|contacto|voluntariado
        interesses|referências|dados pessoais|informações adicionais|contato
        referenties|persoonlijke gegevens|persoonlijke informatie|contactgegevens|vrijwilligerswerk
        interessi|referenze|dati personali|contatti|volontariato
        趣味|志望動機|联系方式|個人資料|个人信息|兴趣爱好|المعلومات الشخصية|البيانات الشخصية|الهوايات|المراجع""",
}
_SECTIONS = {
    " ".join(fold(heading).split()): section
    for section, headings in _HEADINGS.items()
    for heading in re.split(r"[|\n]", headings)
    if heading.strip()
}
# "Ausbildung und Qualifikationen", "Formation / Diplômes": the first part names the section.
_JOINED = re.compile(r"\s{0,3}[&/,、・]\s{0,3}|\s(?:und|et|y|e|en|ed|and|و)\s")
_HEADING_MAX_CHARS = 60
_HEADING_MAX_WORDS = 5


def heading_section(line: str) -> str | None:
    """The section a heading in any of these languages opens, for a line that is nothing but the heading."""
    if len(line) > _HEADING_MAX_CHARS:
        return None
    text = " ".join(re.sub(r"^[\W_]+|[\W_]+$", "", fold(line)).split())
    if text in _SECTIONS:
        return _SECTIONS[text]
    parts = _JOINED.split(text)
    return _SECTIONS.get(parts[0]) if len(parts) > 1 and len(text.split()) <= _HEADING_MAX_WORDS else None


# Words of a job title (folded text).
_TITLE_WORD = re.compile(
    r"\b(?:engineer|developer|analyst|consultant|manager|lead|architect|intern|trainee|apprentice|specialist|"
    r"administrator|designer|scientist|tester|programmer|associate|assistant|executive|officer|director|head|"
    r"president|vp|founder|co-founder|owner|partner|coordinator|representative|accountant|advisor|technician|"
    r"researcher|lecturer|professor|teacher|supervisor|member|staff|sde|sdet|sre|qa|devops|cto|ceo|cfo|coo|fellow|"
    r"freelancer|contractor|instructor|writer|editor|recruiter|strategist|auditor|scrum master|product owner|"
    r"nurse|pharmacist|paralegal|attorney|clerk|cashier|receptionist|secretary|bookkeeper|planner|electrician|chef|"
    r"ingenieur\w{0,3}|ingenier[oa]|engenheir[oa]|ingegnere|entwickler(?:in)?|developpeu(?:r|se)|desarrollador[a]?|"
    r"desenvolvedor[a]?|sviluppat(?:ore|rice)|ontwikkelaar|\w{0,12}pfleger(?:in)?|infirmi(?:er|ere)|enfermer[oa]|"
    r"infermier[ea]|verpleegkundige|\w{0,12}buchhalter(?:in)?|comptable|contable|contador[a]?|contabile|boekhouder|"
    r"\w{0,16}leiter(?:in)?|\w{0,16}berater(?:in)?|\w{0,16}verkaufer(?:in)?|kauf(?:mann|frau)|responsable|responsabile|"
    r"gerente|directeur|directrice|diret(?:or|ora|tore|trice)|analist[ae]?|analyste|consult(?:or|ora|ante?|ent)|consulente|"
    r"vend(?:eur|euse|edor|edora|itore)|asistente|assistent[ei]?|tecnico|technicien(?:ne)?|professeur|profesor[a]?|"
    r"insegnante|lehrer(?:in)?|medewerker|beheerder|administrad(?:or|ora))\b|"
    + fold("エンジニア|マネージャー|開発者|工程师|工程師|经理|經理|会计|會計|مهندس|مدير|محاسب|مطور|ممرض")
)


def names_a_title(text: str) -> bool:
    """The text holds a word of a job title ("Marketing Manager", "Krankenpfleger")."""
    return bool(_TITLE_WORD.search(fold(text)))


# A dated line that is a course of study, not a job, in a resume with no headings the parser knows.
STUDY = re.compile(
    r"\b(?:grado en|licenciatura|licenciado|bacharelado|graduacao|mestrado|doctorado|doutorado|abitur|studium|"
    r"ausbildung zu[mr]|baccalaureat|licence|laurea|formacion profesional|bachelorstudi\w{0,4}|masterstudi\w{0,4})\b|"
    r"学士|修士|卒業|入学|本科|硕士|碩士|بكالوريوس|ماجستير"
)


def _word_set(words: str) -> frozenset[str]:
    return frozenset(words.split())


# Short everyday words that tell the language of a text. Words that are also English ("die", "no", "met", "on") are
# left out of the other lists, and words shared with English ("in", "a") out of both.
_ENGLISH = _word_set("the and of for with to by from at using our which that across into on as is are was were an")
_FOREIGN = _word_set(
    "von mit fur und der das bei auf zur zum im dem des eine einer als sowie durch nach uber "
    "de del la en con para por y una como "
    "em com da dos das os uma ao pelo pela nas nos "
    "et les du dans avec le aux une chez "
    "het een voor bij naar "
    "di il della dei delle nel nella alla gli"
)
# Languages whose headings and month names aren't known here: sv, no, da, pl, cs, tr, ro, fi, hu, id, vi.
_UNREAD = _word_set(
    "och som med til og ved av hos samt oraz przez dla przy sie jest nebo jako jsem ve ile icin bir olarak pentru "
    "sau seka etta valamint dan yang dengan untuk pada cua va cho trong cac"
)
_UNREAD_MIN_WORDS = 3
_SCRIPT_SHARE = 0.5


def _script_share(text: str, names: tuple[str, ...]) -> float:
    """The share of the text's letters whose Unicode name starts with one of the script names."""
    letters = [c for c in text if c.isalpha()]
    return sum(unicodedata.name(c, "").startswith(names) for c in letters) / len(letters) if letters else 0.0


def _words(text: str) -> list[str]:
    """The text's plain words, folded: no capitals ("MIT" is not the German "mit") and no parts of a name or an
    address ("example.com")."""
    found = re.findall(r"(?<![\w.@/-])[^\W\d_]{1,40}(?![\w@/-]|\.\w)", text)
    return [fold(w) for w in found if len(w) == 1 or not w.isupper()]


def is_english(text: str) -> bool:
    """False when the text is clearly in another language; True for English and for text too short to tell."""
    if _script_share(text, ("LATIN",)) < _SCRIPT_SHARE and any(c.isalpha() for c in text):
        return False
    words = _words(text)
    foreign = sum(w in _FOREIGN or w in _UNREAD for w in words)
    return foreign <= sum(w in _ENGLISH for w in words)


def unread_language(text: str) -> bool:
    """True when a resume is in a language whose headings and dates aren't known here (Polish, Swedish, Russian,
    Hindi), so its years can't be trusted: jobs and degrees look alike and months go unread."""
    if any(c.isalpha() for c in text) and _script_share(text, ("LATIN", "CJK", "HIRAGANA", "KATAKANA", "ARABIC")) < (
        _SCRIPT_SHARE
    ):
        return True
    words = _words(text)
    unread = sum(w in _UNREAD for w in words)
    return unread >= _UNREAD_MIN_WORDS and unread > sum(w in _ENGLISH or w in _FOREIGN for w in words)
