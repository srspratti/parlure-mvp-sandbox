"""Seed demo data:  python -m app.seed
Creates prof@parlure.app / eleve@parlure.app (password: demo1234), one
published Québécois A1 course with prerequisite locking, and a seeded
Q&A bank so the dedup flow is demoable immediately."""
import json

from .db import Base, SessionLocal, engine
from .models import (Answer, Course, Enrollment, Lesson, Module,
                     ModulePrereq, Question, User)
from .security import hash_password

Q = lambda **kw: kw  # readability helper


def lesson(module_id, i, title, type_, minutes, content):
    return Lesson(module_id=module_id, order_index=i, title=title, type=type_,
                  est_minutes=minutes,
                  content_json=json.dumps(content, ensure_ascii=False))


def run() -> None:
    Base.metadata.create_all(engine)
    db = SessionLocal()
    if db.query(User).filter_by(email="prof@parlure.app").first():
        print("Seed déjà présent — rien à faire.")
        return

    # Sandbox pilot: everyone is "gold". Tiers/payments are out of scope for
    # beta testing, so we remove tier asymmetry between test accounts.
    prof = User(email="prof@parlure.app", name="Sophie Tremblay", role="teacher",
                tier="gold", password_hash=hash_password("demo1234"))
    eleve = User(email="eleve@parlure.app", name="Amina Diallo", role="learner",
                 tier="gold", password_hash=hash_password("demo1234"))
    db.add_all([prof, eleve])
    db.flush()

    c = Course(teacher_id=prof.id, title="Québécois 101 — Survivre à ton premier hiver",
               status="published", description=(
                   "Cours A1 pour nouveaux arrivants : salutations, expressions "
                   "essentielles et petites conversations du quotidien — en vrai "
                   "français québécois, pas en français de manuel parisien."))
    db.add(c)
    db.flush()

    # ---------------- Module 1 : Salutations ----------------
    m1 = Module(course_id=c.id, order_index=0, title="Salutations & premiers mots",
                est_minutes=18)
    db.add(m1); db.flush()
    db.add_all([
        lesson(m1.id, 0, "Allô ! Les salutations québécoises", "text", 5, {"body": (
            "### Dire bonjour, version Québec\n\n"
            "Au Québec, « **Allô !** » s'utilise en personne, pas seulement au téléphone. "
            "« **Bonjour** » peut aussi vouloir dire *au revoir* en fin de journée !\n\n"
            "| Expression | Contexte | Équivalent FR |\n"
            "|---|---|---|\n"
            "| Allô ! | ami·e·s, collègues | Salut ! |\n"
            "| Bon matin ! | le matin (calque de good morning) | Bonjour |\n"
            "| Ça va-tu ? | question informelle | Ça va ? |\n"
            "| Bienvenue ! | réponse à « merci » | De rien |\n\n"
            "> Le fameux « **-tu** » de question : « Tu viens-tu ? », « C'est-tu loin ? » — "
            "une particule interrogative 100 % québécoise.")}),
        lesson(m1.id, 1, "Écoute : deux collègues se croisent", "audio", 4, {
            "body": "Écoute sans lire, puis réécoute avec la transcription.",
            "transcript": ("— Allô Karim ! Ça va-tu ?\n"
                           "— Ben oui, pis toi ?\n"
                           "— Pas pire, pas pire. Y fait-tu assez frette à matin !\n"
                           "— Mets-en ! Moins vingt, c'est pas des farces.\n"
                           "— Bon ben… bonne journée là !\n"
                           "— Toi de même. Bye !"),
            "tts_note": "render with fr-CA voice"}),
        lesson(m1.id, 2, "À toi : présente-toi en 30 secondes", "speaking", 3, {
            "prompt": ("Enregistre-toi : ton nom, d'où tu viens, depuis quand tu es "
                       "au Québec. Utilise « Allô » et termine avec « bonne journée là ! »"),
            "model_answer": ("Allô ! Moi c'est Amina, je viens du Sénégal pis ça fait "
                             "six mois que je suis à Montréal. Bonne journée là !")}),
        lesson(m1.id, 3, "Quiz — Salutations", "quiz", 6, {"questions": [
            Q(q="Comment répond-on souvent à « merci » au Québec ?",
              options=["Bienvenue !", "Je vous en prie de rien", "Pas de problème monsieur", "Voilà !"],
              answer=0, explain="« Bienvenue ! » = de rien (calque de you're welcome)."),
            Q(q="« Ça va-tu ? » signifie…",
              options=["Est-ce que ça va ?", "Où vas-tu ?", "Tu t'en vas ?", "Ça te va ?"],
              answer=0, explain="Le « -tu » postverbal marque la question informelle."),
            Q(q="« Y fait frette » veut dire :",
              options=["Il fait très froid", "Il fait frais", "Il est pressé", "Il fait nuit"],
              answer=0, explain="« Frette » = très froid. Indispensable en janvier."),
            Q(q="« Bon matin ! » est…",
              options=["une salutation matinale courante au Québec",
                       "une erreur que personne ne dit", "réservé aux enfants", "de l'argot criminel"],
              answer=0, explain="Calque de good morning, très répandu au Québec."),
        ]}),
    ])

    # ---------------- Module 2 : Expressions du quotidien ----------------
    m2 = Module(course_id=c.id, order_index=1, title="Expressions essentielles du quotidien",
                est_minutes=20)
    db.add(m2); db.flush()
    db.add(ModulePrereq(module_id=m2.id, requires_module_id=m1.id, min_quiz_score=60))
    db.add_all([
        lesson(m2.id, 0, "Le kit de survie : 10 expressions", "text", 6, {"body": (
            "### À apprendre par cœur\n\n"
            "| Québécois | Sens | Exemple |\n"
            "|---|---|---|\n"
            "| C'est correct | ça va, pas de souci | « Excuse-moi ! — C'est correct. » |\n"
            "| Mets-en ! | et comment ! | « Y fait frette ! — Mets-en ! » |\n"
            "| C'est plate | c'est ennuyant / dommage | « Le cours est annulé. — Ah, c'est plate. » |\n"
            "| Pantoute | pas du tout | « Tu comprends ? — Pantoute ! » |\n"
            "| Un char | une voiture | « J'ai pris mon char. » |\n"
            "| Ma blonde / mon chum | ma copine / mon copain | « Je te présente ma blonde. » |\n"
            "| Magasiner | faire du shopping | « On va magasiner samedi. » |\n"
            "| Jaser | bavarder | « Viens, on va jaser. » |\n"
            "| Une piasse | un dollar | « Ça coûte dix piasses. » |\n"
            "| Faque | donc, alors | « Faque, tu viens ou pas ? » |")}),
        lesson(m2.id, 1, "Écoute : au dépanneur", "audio", 4, {
            "body": "Un client jase avec la caissière au dépanneur (petite épicerie de quartier).",
            "transcript": ("— Bonjour ! Juste ça ?\n"
                           "— Oui, pis un billet de loto s'il vous plaît.\n"
                           "— Ça va faire huit piasses et quart.\n"
                           "— Voyons donc, c'est rendu cher pareil…\n"
                           "— Mets-en ! Bon ben, bonne chance avec la loto là !\n"
                           "— Merci, bonne journée !\n— Bienvenue !"),
            "tts_note": "render with fr-CA voice"}),
        lesson(m2.id, 2, "Quiz — Expressions", "quiz", 6, {"questions": [
            Q(q="« C'est plate » signifie :", options=["c'est ennuyant ou dommage",
              "c'est plat (relief)", "c'est délicieux", "c'est bruyant"],
              answer=0, explain="Sens figuré : ennuyant, décevant, dommage."),
            Q(q="Que veut dire « pantoute » ?", options=["pas du tout", "peut-être",
              "partout", "à bientôt"], answer=0,
              explain="Contraction de « pas en tout » → pas du tout."),
            Q(q="« Ma blonde », c'est :", options=["ma copine", "ma bière blonde",
              "ma sœur", "ma collègue"], answer=0,
              explain="Blonde = copine ; chum = copain (peu importe la couleur de cheveux !)"),
            Q(q="« Magasiner », c'est :", options=["faire les boutiques", "ranger l'entrepôt",
              "lire des magazines", "négocier"], answer=0,
              explain="Verbe 100 % québécois pour faire du shopping."),
            Q(q="Un « dépanneur » est :", options=["une petite épicerie de quartier",
              "un mécanicien", "un serrurier", "un plombier"], answer=0,
              explain="Le dép' : ouvert tard, on y trouve de tout."),
        ]}),
    ])

    # ---------------- Module 3 : Conversation ----------------
    m3 = Module(course_id=c.id, order_index=2, title="Ta première vraie conversation",
                est_minutes=15)
    db.add(m3); db.flush()
    db.add(ModulePrereq(module_id=m3.id, requires_module_id=m2.id, min_quiz_score=60))
    db.add_all([
        lesson(m3.id, 0, "Structurer une petite jasette", "text", 5, {"body": (
            "### La recette d'une jasette réussie\n\n"
            "1. **Ouvrir** : « Allô ! Ça va-tu ? »\n"
            "2. **La météo** (sujet national) : « Y fait frette, hein ? » / « Toute une "
            "belle journée ! »\n"
            "3. **Réagir** : « Mets-en ! », « Voyons donc ! », « C'est correct. »\n"
            "4. **Clore** : « Bon ben, je te laisse là. Bonne journée ! »\n\n"
            "> « **Là** » en fin de phrase adoucit tout : « Bye là ! », « OK là. »")}),
        lesson(m3.id, 1, "À toi : jase avec ton prof", "speaking", 4, {
            "prompt": ("Dans le fil vocal, lance une jasette complète : salutation, "
                       "commentaire météo, une question avec « -tu », et une clôture. "
                       "Ton prof te répondra avec sa voix !"),
            "model_answer": ("Allô Sophie ! Ça va-tu ? Y fait assez beau aujourd'hui, "
                             "hein ? Toi, tu restes-tu proche du métro ? Bon ben, je te "
                             "laisse là — bonne journée !")}),
        lesson(m3.id, 2, "Quiz final du parcours", "quiz", 6, {"questions": [
            Q(q="Quel mot adoucit une fin de phrase québécoise ?",
              options=["là", "donc", "hein", "tsé"], answer=0,
              explain="« Bye là ! », « OK là » — petit mot, grand effet."),
            Q(q="Le sujet de conversation universel au Québec :",
              options=["la météo", "la politique française", "l'opéra", "le cricket"],
              answer=0, explain="La météo — surtout l'hiver, évidemment."),
            Q(q="« Faque » sert à :", options=["enchaîner (donc/alors)", "refuser",
              "s'excuser", "compter"], answer=0,
              explain="Contraction de « ça fait que » = donc."),
        ]}),
    ])

    db.add(Enrollment(user_id=eleve.id, course_id=c.id))

    # ---------------- Q&A bank (fuels the dedup demo) ----------------
    bank = [
        ("Quelle est la différence entre « tu » pronom et le « -tu » de question ?",
         "Le « -tu » de question n'est pas le pronom : c'est une particule "
         "interrogative collée au verbe. « Tu viens-tu ? » = « Est-ce que tu "
         "viens ? ». On peut même dire « Ça marche-tu ? » sans personne !"),
        ("Est-ce que « bienvenue » pour dire « de rien » est une erreur ?",
         "Non — au Québec c'est l'usage courant (calque de you're welcome). "
         "En France on dira plutôt « je t'en prie », mais ici « bienvenue ! » "
         "est parfaitement naturel."),
        ("Comment on prononce « frette » ?",
         "Comme « fret » avec un è ouvert : [fʁɛt]. Le double t se prononce. "
         "Écoute la leçon audio du module 1, le mot y apparaît deux fois."),
        ("C'est quoi un dépanneur exactement ?",
         "Une petite épicerie de quartier ouverte tard (le « dép' »). On y "
         "achète lait, pain, loto, etc. Rien à voir avec un garagiste !"),
        ("Peut-on dire « char » dans un contexte professionnel ?",
         "À l'oral entre collègues, oui. À l'écrit professionnel, préfère "
         "« voiture » ou « véhicule ». « Char » est familier mais pas vulgaire."),
    ]
    for qt, at in bank:
        q = Question(course_id=c.id, learner_id=eleve.id, text=qt, status="answered")
        db.add(q); db.flush()
        db.add(Answer(question_id=q.id, teacher_id=prof.id, text=at))

    db.commit()
    print("Seed OK ✓  prof@parlure.app / eleve@parlure.app — mot de passe : demo1234")


if __name__ == "__main__":
    run()
