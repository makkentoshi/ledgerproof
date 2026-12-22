"""Local pseudonymisation of everything that is sent to Claude as text.

Names, IIN/BIN, bank accounts, card numbers, phones and mailbox names are replaced with tokens such as
`[PERSON_3v1]` before a request leaves the machine, and restored locally in the answer. The table that links
tokens to real values lives only in memory for one run. Python keeps checking amounts, quotes and senders
against the ORIGINAL sources, so masking never weakens a check.

`[PERSON_3v1]` and `[PERSON_3v2]` share a root (Karimov / KARIMOVA / Каримова), so Claude can still reason
about relatives and alphabets. Every distinct spelling has its own token: that makes the restore step exact.

Limits, on purpose not hidden:
  * names are found by rules (first names, surname endings, initials, "ИП ...", P2P lines, personal mailboxes).
    A rare name outside all of these can slip through: list it in `private_names.txt` in the month folder and
    check the result with `python -m ledgerproof preview <folder>`, which prints the request and sends nothing. Masking a harmless word costs nothing, missing a name does,
    so the rules lean towards masking too much;
  * this is pseudonymisation, not anonymisation: dates, amounts and company names are still sent;
  * pictures cannot be masked here: see `parsers/ocr.py`, scans are sent only when the user allows it.
"""

from __future__ import annotations

import re
from email.utils import parseaddr
from pathlib import Path
from typing import Any

from .engine import _TRANSLIT

_KINDS = "PERSON|ID|ACCOUNT|CARD|PHONE|MAILBOX|TEXT"
TOKEN_RE = re.compile(rf"\[(?:{_KINDS})_\d+(?:v\d+)?\]")
_LOOSE_TOKEN_RE = re.compile(rf"\[?((?:{_KINDS})_\d+(?:v\d+)?)(?!\d)\]?")     # a model may drop the brackets

# ---------------------------------------------------------------- numbers and addresses
_IBAN_RE = re.compile(r"(?<![A-Za-z0-9])(?:(?i:KZ[ -]?\d{2}(?:[ -]?[0-9A-Z]){16})|[A-Z]{2}\d{2}[A-Z0-9]{11,30}"
                      r"|[A-Z]{2}\d{2}(?: [A-Z0-9]{4}){2,7}(?: [A-Z0-9]{1,3})?)(?![A-Za-z0-9])")
_CARD_RE = re.compile(r"(?<!\d)\d{4}[ -]?(?:\d{4}|[*•xXхХ]{4}|\d{2}[*•xXхХ]{2})[ -]?(?:\d{4}|[*•xXхХ]{4})[ -]?\d{4}(?!\d)"
                      r"|[*•]{1,12}[ ]?\d{4}(?!\d)")
_ACCOUNT20_RE = re.compile(r"(?<!\d)\d{20}(?!\d)")
_PHONE_RE = re.compile(r"(?<![\d.,])(?:\+\d{1,3}|8)[ \-(]*\d{3}[ \-)]*\d{3}[ \-]?\d{2}[ \-]?\d{2}(?![\d]|[.,]\d)"
                       r"|(?<![\w.,+-])7[ \-(]*7\d{2}[ \-)]*\d{3}[ \-]?\d{2}[ \-]?\d{2}(?![\d]|[.,]\d)"
                       r"|\+\d{9,14}(?!\d)"
                       r"|(?<![\w.,+-])\(?7\d{2}\)?[ \-]+\d{3}[ \-]\d{2}[ \-]?\d{2}(?![\d]|[.,]\d)"          # 701 123 45 67
                       r"|(?<![\w.,+-])7(?:0[0-8]|47|7[1-8])\d{7}(?![\d]|[.,]\d)")
# IIN / BIN: solid, or written in groups (850101 300 123, 850101-300123): the third digit starts a month
_ID_RE = re.compile(r"(?<!\d)\d{12}(?!\d)(?![.,]\d{2}(?!\d))"
                    r"|(?<![\d.,])\d\d[01][ \xa0\u202f-]?\d[0-6]\d[ \xa0\u202f-]?\d{3}[ \xa0\u202f-]?\d{3}(?!\d|[.,]\d)")
_EMAIL_RE = re.compile(r"([\w.+\-]+)@([\w\-]+(?:\.[\w\-]+)+)")
_NUMBER_RULES = [("ACCOUNT", _IBAN_RE), ("ACCOUNT", _ACCOUNT20_RE), ("CARD", _CARD_RE), ("ID", _ID_RE), ("PHONE", _PHONE_RE)]

# The last check before sending does not reuse the rules above: it looks for digits that ARE an IIN/BIN or a card number
# by their check digit, whatever stands between them.
_ANY_DIGITS_RE = re.compile(r"(?<!\d)\d(?:[ \xa0\u202f.\-/()_]{0,2}\d){11,15}(?!\d)")


def _is_iin(d: str) -> bool:
    if len(d) != 12 or not 1 <= int(d[2:4]) <= 12:
        return False
    for weights in (range(1, 12), (3, 4, 5, 6, 7, 8, 9, 10, 11, 1, 2)):
        check = sum(int(x) * w for x, w in zip(d, weights)) % 11
        if check != 10:
            return check == int(d[11])
    return False


def _is_card(d: str) -> bool:
    if len(d) != 16 or d[0] not in "23456":
        return False
    return sum(sum(divmod(int(x) * (2 - i % 2), 10)) for i, x in enumerate(d)) % 10 == 0


def clip(text: str, limit: int) -> str:
    """The first `limit` characters, but never half of a word or an identifier: half an IIN would not be recognised."""
    text = text or ""
    if len(text) <= limit:
        return text
    cut = limit
    for rx in (_EMAIL_RE, *(r for _, r in _NUMBER_RULES), re.compile(r"\w+")):
        cut = min([m.start() for m in rx.finditer(text) if m.start() < limit < m.end()], default=cut) if cut == limit else cut
    return text[:cut]


# Role mailboxes say nothing about a person and help the verifier recognise a company
_ROLE_MAILBOX = {"billing", "sales", "info", "noreply", "no", "reply", "support", "accounts", "accounting", "hello", "fin",
                 "contact", "admin", "office", "finance", "invoice", "invoices", "news", "promo", "orders", "buh",
                 "payments", "payment", "bank", "service", "help", "team", "mail", "receipts", "notifications"}
_FREEMAIL = {"gmail.com", "googlemail.com", "mail.ru", "bk.ru", "list.ru", "inbox.ru", "internet.ru", "yandex.ru",
             "yandex.kz", "ya.ru", "outlook.com", "hotmail.com", "live.com", "yahoo.com", "icloud.com", "me.com",
             "proton.me", "protonmail.com", "mail.kz", "rambler.ru"}

# ---------------------------------------------------------------- person names (compared after transliteration)
_FIRST_NAMES = set("""
abai abay abylai adil adilet adilzhan aida aidana aidar aidos aigerim aigul aikerim ainur aisha aisulu aizhan akmaral
alexander alexandra alexey alexei alikhan alihan alina alisher aliya aliy almas almat almaz altynai aman amina amir anar anara
anel anna anton anvar arailym ardak arman arsen artem artyom aruzhan asel assel asem asemgul askar aslan assem ayan azamat azat
bagdat baurzhan bauyrzhan bekzat bekzhan berik beibut bolat botagoz daniyar daniya dana danila daria darkhan darhan dastan daulet
dauren david denis diana dias didar dilnaz dinara dinmukhamed dmitri dmitrii dmitriy dmitry ekaterina elena eldar elmira elnur erbol
erkebulan erlan ermek ernar esen evgenii evgeniy evgeniya evgeny fatima galina galiya galym gaukhar gauhar georgii gulnara gulnaz gulmira
gulsara guldana igor ilya inna irina islam ivan kairat kamila karina karlygash kirill kristina ksenia kseniya kuanysh kuralai
laura leila lyazzat lyudmila ludmila lyubov madi madina maksat maksim maxim margulan marat maria mariya marina meruert
mikhail mihail miras mukhtar muhtar murat nadezhda natalia nataliya natalya nazerke nazym nikita nikolai nikolay nurbol nurgul
nurlan nursultan nurzhan oksana oleg olga olzhas oralbek pavel petr polina rashid raushan rinat roman ruslan rustam saltanat samat
saniya saule sergei sergey serik serzhan sholpan sofia sofiya stanislav svetlana svyatoslav talgat tatiana tatyana temirlan timur togzhan
tolegen ulan ulzhan vadim valentina valeria valeriya valerii vasilii vasiliy venera veronika victor victoria viktor viktoriya vitalii vitaliy
vladimir vladislav vyacheslav yana yaroslav yekaterina yelena yerbol yerlan yermek yulia yuliya yurii yuriy zamira zarina zere zhanar zhanara
zhandos zhanel zhanna zhansaya zhanibek zhasulan zhazira zhomart zhuldyz zinaida zulfiya
yerasyl erasyl madiyar mereke merei sanzhar shyngys zhangir ilyas yelzhan elzhan nurislam ramazan rakhat rahat saken sabina sabyr
saniyar tair tamerlan tomiris ualikhan yersultan ersultan zhanat zhaina ayala ayaulym balnur dariga enlik fariza gulim inkar kamshat korkem
malika moldir nargiz nurai raikhan sandugash symbat togzhan ulpan umit zhanerke zhibek kuat kuralay meirzhan nurlybek orazbek sultan
bogdan vera nadezda lidiya larisa lyudmyla tamara raisa zoya eduard gennadiy gennadii grigoriy grigorii leonid matvei nikolaj
andrew andrey andrei anthony benjamin charles christopher daniel edward elizabeth emily emma george hannah henry jack
james jennifer jessica john jonathan joseph julia kate katherine kevin laura linda lucas maria martin mary matthew michael
nancy nicholas oliver patrick paul peter philip rachel rebecca richard robert samuel sarah sophia stephen steven susan
thomas timothy william
""".split())
_CASE_ENDINGS = ("", "a", "u", "e", "y", "i", "oj", "oi", "ej", "ei", "ya", "yu", "om", "em", "ym", "im")
_SURNAME_RE = re.compile(r"^([a-z]{2,}?(?:ov|ev|yev))(?:a|u|e|y|oj|oi|ym|im|yh|ih)?$|^([a-z]{3,}enko)$"
                         r"|^([a-z]{3,}(?:uly|kyzy|ovich|evich|ovna|evna))(?:a|u|e|y|oj|oi|em|om)?$")
# Kazakh names are built from a small set of second parts: Altyn-bek, Seit-kali, Meiram-gul, Nur-zhan
_KZ_NAME_RE = re.compile(r"^[a-z]{2,}(?:bek|bekov|bai|baj|bay|gul|kul|zhan|gali|kali|khan|han|nur|bergen|berdi|geldi|keldi|"
                         r"myrza|mirza|tai|taj|tay|gerim|syl|lyk|bolat|murat|zhigit)(?:a|u|e|y|ya|yu|om|em)?$")
# look like surnames after transliteration but are ordinary words or places
_NOT_A_SURNAME = {"osnova", "snova", "gotova", "gotov", "gotovy", "slova", "slov", "nova", "kieva", "kiev", "dogovorov", "tovarov",
                  "schetov", "dokumentov", "rabotnikov", "srokov", "aktov", "platezhej", "klientov", "srokov", "usloviya",
                  "uslov", "vyvod", "rostov", "rostova", "saratov", "saratova", "azov", "chekov", "nalogov", "perevodov",
                  "materialov", "produktov", "chasov", "mesyatsev", "dnej", "raskhodov", "rashodov", "dohodov", "vznosov", "prev",
                  "podarkov", "bolashak", "ebay", "pixabay", "zhurnal", "zhyldyk", "ajlyk", "zhumysshy", "salyk", "bajlyk", "biletov", "zakazov", "noutbukov", "servisov", "servera", "ostrov", "pokrov", "zdorov", "zdorova",
                  "novyh", "novy", "novym", "novoj"}
# capitalised words that stand next to names in bank lines, e-mails and documents but are not names
_GENERIC = set("""
too tov ao ip ooo zao pao llc ltd llp inc gmbh sarl corp co sa plc kh pk gu kgu nao
oplata oplatu perevod perevoda platezh postuplenie zachislenie spisanie vozvrat predoplata avans zarplata komissiya po za ot dlya na
schet schetu schetam scheta invojs invoice dogovor dogovoru akt nakladnaya chek kvitantsiya uslugi uslug usluga tovar rabot raboty
nds ndsom bez knp kbk bin iin iik bik kaspi halyk forte jusan bereke freedom bank bcc altyn gold pay qr pos swift
kzt usd eur rub gbp cny tenge tg
almaty astana shymkent karaganda aktobe atyrau aktau kazakhstan kazahstan rk city gorod ulitsa kz ru com net www http https
payment transfer card purchase refund incoming outgoing from to the and for with your our dear hello hi thanks thank regards best
sincerely receipt total bill vendor customer account statement order number date amount fee service services office studio group trade
company market store shop labs software cloud print logistics media digital design solutions consulting finance billing sales support
zdravstvujte dobryj dobroe den utro vecher privet uvazhaemyj uvazhaemaya uvazheniem spasibo pozhalujsta nashi vash vasha vashi my vy ya on ona oni
eto vse so iz ili pri kak chto gde summa summu data nomer otpravitel poluchatel platelschik naznachenie kontragent klient
january february march april may june july august september october november december
yanvar fevral mart aprel maj iyun iyul avgust sentyabr oktyabr noyabr dekabr yanvarya fevralya marta aprelya maya iyunya iyulya avgusta
sentyabrya oktyabrya noyabrya dekabrya monday tuesday wednesday thursday friday
wise payoneer upwork paypal stripe visa mastercard google amazon aws openai figma notion adobe apple microsoft yandex
p2p ai system note reconciler tx inv
""".split())

# a document party made only of two or three capitalised words, without a legal form or a trade word, is a person
_PARTY_RE = re.compile(r"\s*[^\W\d_]+(?:[ \t]+[^\W\d_]+){1,2}\s*")
NAMES_FILE = "private_names.txt"     # optional, in the month folder: extra words to hide, one or more per line

_WORD_RE = re.compile(r"[^\W\d_]+(?:['’ʼ][^\W\d_]+)?")
_LETTERS_RE = re.compile(r"[^\W\d_]+")
_INITIAL_AFTER_RE = re.compile(r"([^\W\d_]{3,})\s+[^\W\d_]\.(?:\s*[^\W\d_]\.)?")
_INITIAL_BEFORE_RE = re.compile(r"(?<![^\W_])[^\W\d_]\.\s*(?:[^\W\d_]\.\s*)?([^\W\d_]{3,})")
_SOLE_PROP_RE = re.compile(r"(?<![^\W_])(?:ИП|ЖК|IP|Жеке кәсіпкер|Индивидуальный предприниматель)\s+[\"«“]?"
                           r"((?:[^\W\d_]+[\s.]*){1,3})", re.I)
# a person usually follows: "Зарплата Садық Б.", "Перевод от ...", "С уважением, ...". A company here may be masked too: harmless
_LEAD_IN_RE = re.compile(r"(?<![^\W_])(?:зарплат\w*|з/п|зп|аванс\w*|алимент\w*|отпускн\w*|стипенди\w*|жалақы|перевод(?:\s+средств)?|аудару|төлем|"
                         r"аударым|отправител\w*|получател\w*|плательщик|жіберуші|алушы|от|физ\.?\s*лиц\w*|фл|"
                         r"с уважением|құрметпен|(?:best |kind )?regards|sincerely|transfer (?:from|to)|salary|payroll)"
                         r"(?:\s+(?:от|для|на|клиенту|from|to))?\s*[,:]?\s+((?:[^\W\d_]+[ \t.]*){1,3})", re.I)
_P2P_RE = re.compile(r"p2p|с карты на карту|card to card|перевод (?:от|клиенту|физ)|клиентке|клиенту каспи", re.I)


def _tr(word: str) -> str:
    return re.sub(r"[^a-z]", "", word.lower().translate(_TRANSLIT))


def _first_name_root(t: str) -> str | None:
    if t in _FIRST_NAMES:
        return t
    for end in _CASE_ENDINGS[1:]:
        if t.endswith(end) and len(t) - len(end) >= 3:
            stem = t[: -len(end)]
            for cand in (stem, stem + "a", stem + "ya", stem + "j", stem + "y", stem + "i"):
                if len(cand) >= 4 and cand in _FIRST_NAMES:
                    return cand
    return None


def _root(t: str) -> str:
    """One root for the gender and case forms of a name."""
    m = _SURNAME_RE.match(t)
    if m:
        return next(g for g in m.groups() if g)
    return _first_name_root(t) or t


def _is_cap(word: str) -> bool:
    return word[:1].isupper()


def _could_be_name(word: str) -> bool:
    t = _tr(word)
    return _is_cap(word) and len(t) >= 2 and t not in _GENERIC


class Masker:
    """Two steps: `learn` collects names from every source of the month, `mask` replaces them everywhere (also in
    lower case and inside file names and addresses). `unmask` restores the exact original spelling."""

    def __init__(self) -> None:
        self._roots: set[str] = set()
        self._forced: set[str] = set()
        self._token_of: dict[tuple[str, str], str] = {}
        self._value_of: dict[str, str] = {}
        self._person_no: dict[str, int] = {}
        self._person_forms: dict[str, int] = {}
        self._count: dict[str, int] = {}

    # ---------- learning ----------
    def _learn_word(self, word: str) -> None:
        word = re.sub(r"['’ʼ]s$", "", word)
        t = _tr(word)
        if len(t) >= 2 and t not in _GENERIC:
            self._roots.add(_root(t))

    def learn(self, text: str) -> None:
        text = text or ""
        text = re.sub(r"['’ʼ]s(?![^\W_])", "  ", text)      # possessive: "Aliya's invoice"
        words = list(_WORD_RE.finditer(text))
        hit = [False] * len(words)
        for i, m in enumerate(words):
            w = m.group()
            t = _tr(w)
            if not _is_cap(w) or t in _GENERIC or t in _NOT_A_SURNAME:
                continue
            if (_first_name_root(t) or (len(t) >= 5 and _SURNAME_RE.match(t)) or (len(t) >= 6 and _KZ_NAME_RE.match(t))):
                hit[i] = True
        # typed in lower case: only a pair such as "асылхан жумабаев", because single words are too ambiguous
        for a, b in zip(words, words[1:]):
            if not re.fullmatch(r"[ \t]+", text[a.end():b.start()]) or _is_cap(a.group()) or _is_cap(b.group()):
                continue
            pair = [_tr(a.group()), _tr(b.group())]
            if any(t in _GENERIC or t in _NOT_A_SURNAME for t in pair):
                continue
            first = [bool(_first_name_root(t)) or (len(t) >= 6 and bool(_KZ_NAME_RE.match(t))) for t in pair]
            if any(first) and all(f or (len(t) >= 5 and _SURNAME_RE.match(t)) for f, t in zip(first, pair)):
                self._learn_word(a.group())
                self._learn_word(b.group())
        for i in [k for k, h in enumerate(hit) if h]:
            self._learn_word(words[i].group())
            # the neighbour of a first name or a surname is usually the other half: "Kim Sergey", "Жақсылық Төлегенов"
            for j in (i - 1, i + 1):
                if 0 <= j < len(words) and not hit[j] and _could_be_name(words[j].group()):
                    a, b = (words[j], words[i]) if j < i else (words[i], words[j])
                    if re.fullmatch(r"[ \t]+", text[a.end():b.start()]):
                        self._learn_word(words[j].group())
        for rx in (_INITIAL_AFTER_RE, _INITIAL_BEFORE_RE):
            for m in rx.finditer(text):
                if _could_be_name(m.group(1)):
                    self._learn_word(m.group(1))
        for rx in (_SOLE_PROP_RE, _LEAD_IN_RE):
            for m in rx.finditer(text):
                for w in _WORD_RE.findall(m.group(1)):
                    if not _could_be_name(w):
                        break
                    self._learn_word(w)

    def learn_transaction(self, description: str) -> None:
        if description and description == description.lower():      # a bank line without capitals: read it as a title
            description = description.title()
        self.learn(description)
        if _P2P_RE.search(description or ""):      # card-to-card transfer: every remaining word is a person
            for w in _WORD_RE.findall(_P2P_RE.sub(" ", description)):
                if _could_be_name(w) and len(_tr(w)) >= 3:
                    self._learn_word(w)

    def learn_sender(self, sender: str) -> None:
        """A personal mailbox on a public mail host: the display name and the mailbox name are a person."""
        self.learn(sender)
        display, addr = parseaddr(sender or "")
        local, _, domain = addr.partition("@")
        if domain.lower() in _FREEMAIL:
            for w in _WORD_RE.findall(display):
                if _could_be_name(w) and len(_tr(w)) >= 3:
                    self._learn_word(w)

    def learn_party(self, name: str) -> None:
        self.learn(name)
        words = _WORD_RE.findall(name or "")
        if _PARTY_RE.fullmatch(name or "") and all(_could_be_name(w) for w in words):
            for w in words:
                self._learn_word(w)

    def learn_file(self, path: Path) -> None:
        """The user's own list. Every word in it is hidden, whatever the rules think."""
        try:
            text = Path(path).read_text(encoding="utf-8-sig")
        except FileNotFoundError:
            return
        for w in _WORD_RE.findall(text):
            t = _tr(w)
            if len(t) >= 2:
                self._roots.add(_root(t))
                self._forced.add(_root(t))

    def learn_inputs(self, inputs: Any) -> None:
        statements = inputs.statements or ([inputs.statement] if inputs.statement else [])
        for st in statements:
            for t in st.transactions:
                self.learn_transaction(t.description)
        for d in inputs.documents:
            self.learn_party(d.vendor)
            self.learn_party(d.counterparty)
            self.learn(d.evidence.quote)
        for m in inputs.emails:
            self.learn_sender(m.sender)
            self.learn(m.subject)
            self.learn(m.body)

    # ---------- tokens ----------
    def _token(self, kind: str, value: str) -> str:
        key = (kind, value)
        if key not in self._token_of:
            if kind == "PERSON":
                root = _root(_tr(value))
                no = self._person_no.setdefault(root, len(self._person_no) + 1)
                self._person_forms[root] = self._person_forms.get(root, 0) + 1
                name = f"PERSON_{no}v{self._person_forms[root]}"
            else:
                self._count[kind] = self._count.get(kind, 0) + 1
                name = f"{kind}_{self._count[kind]}"
            self._token_of[key] = f"[{name}]"
            self._value_of[name] = value
        return self._token_of[key]

    def _is_person(self, word: str) -> bool:
        t = _tr(word)
        if len(t) < 2:
            return False
        root = _root(t)
        return root in self._forced or (t not in _GENERIC and root in self._roots)

    def _mask_words(self, text: str) -> str:
        def one(m: re.Match) -> str:
            return self._token("PERSON", m.group()) if self._is_person(m.group()) else m.group()
        # whole words first (O'Brien), then the parts around an apostrophe ("Aliya's")
        return _WORD_RE.sub(lambda m: one(m) if self._is_person(m.group()) else _LETTERS_RE.sub(one, m.group()), text)

    def _mask_address(self, m: re.Match) -> str:
        local, domain = m.group(1), m.group(2)
        masked = self._mask_words(local)
        parts = {p for p in re.split(r"[.+\-_\d]+", local.lower()) if p}
        # whatever is left of a personal mailbox is hidden as a whole; role mailboxes and vendor mailboxes stay
        if masked == local and not parts & _ROLE_MAILBOX and not (parts & set(re.split(r"[.\-]", domain.lower()))):
            masked = self._token("MAILBOX", local)
        return f"{masked}@{self._mask_words(domain)}"

    # ---------- public ----------
    def mask(self, text: str) -> str:
        """Replace personal data with tokens. Text that already looks like a token is data too (an e-mail can
        contain a forged `[PERSON_1v1]`), so it is hidden behind a TEXT token and restored unchanged."""
        if not text:
            return text
        done: list[str] = []

        def keep(token: str) -> str:
            done.append(token)
            return f"\x00{len(done) - 1}\x00"

        out = text.replace("\x00", "")
        out = _LOOSE_TOKEN_RE.sub(lambda m: keep(self._token("TEXT", m.group())), out)
        out = _EMAIL_RE.sub(lambda m: keep(self._mask_address(m)), out)
        for kind, rx in _NUMBER_RULES:
            out = rx.sub(lambda m, k=kind: keep(self._token(k, m.group())), out)
        out = self._mask_words(out)
        return re.sub(r"\x00(\d+)\x00", lambda m: done[int(m.group(1))], out)

    def mask_tree(self, value: Any, skip: frozenset[str] = frozenset()) -> Any:
        """`mask` for JSON-like data; keys in `skip` (amounts, dates, currencies) stay as they are."""
        if isinstance(value, dict):
            return {k: v if k in skip else self.mask_tree(v, skip) for k, v in value.items()}
        if isinstance(value, (list, tuple)):
            return [self.mask_tree(v, skip) for v in value]
        return self.mask(value) if isinstance(value, str) else value

    def unmask(self, text: str) -> str:
        return _LOOSE_TOKEN_RE.sub(lambda m: self._value_of.get(m.group(1), m.group()), text or "")

    def unmask_tree(self, value: Any) -> Any:
        if isinstance(value, dict):
            return {k: self.unmask_tree(v) for k, v in value.items()}
        if isinstance(value, list):
            return [self.unmask_tree(v) for v in value]
        return self.unmask(value) if isinstance(value, str) else value

    def leaks(self, text: str) -> list[str]:
        """Last check on a ready request: known names or numeric identifiers that are still readable."""
        clean = TOKEN_RE.sub(" ", text).replace("\\n", " ").replace("\\r", " ").replace("\\t", " ")
        found = [m.group() for _, rx in _NUMBER_RULES for m in rx.finditer(clean)]
        for m in _ANY_DIGITS_RE.finditer(clean):
            digits = re.sub(r"\D", "", m.group())
            if _is_iin(digits) or _is_card(digits):
                found.append(m.group())
        return found + [w for w in _LETTERS_RE.findall(clean) if self._is_person(w)]

    def stats_for(self, data: Any) -> dict[str, int]:
        """Mask `data` (so its tokens exist) and return the counts."""
        self.mask_tree(data, frozenset({"amount", "date", "currency", "original"}))
        return self.stats

    @property
    def stats(self) -> dict[str, int]:
        """How many different values were hidden, by kind (safe to show: no values)."""
        out = {k.lower(): n for k, n in self._count.items() if k != "TEXT"}
        if self._person_no:
            out["person"] = len(self._person_no)
        return out
