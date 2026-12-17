import { useEffect, useEffectEvent, useRef, useState } from "react";

import { useAuth } from "../auth";
import { Avertissement, MessageErreur } from "../components/Avertissement";
import { Lien } from "../components/Lien";
import { useDonnees } from "../hooks/useDonnees";
import { formaterDate, formaterNombre } from "../lib/nombres";
import { useNavigation } from "../navigation";
import * as api from "../services/api";

const RACCOURCIS = [
  {
    titre: "Expliquer mon score",
    detail: "Ce qui pèse sur votre dernière estimation.",
    question: "Pourquoi ai-je ce score ?",
    icone: "etoile",
  },
  {
    titre: "Mes conseils",
    detail: "Les conseils enregistrés avec votre prédiction.",
    question: "Quel conseil me donner ?",
    icone: "crayon",
  },
  {
    titre: "Ce qui me freine",
    detail: "Les facteurs qui font baisser votre score estimé.",
    question: "Quels facteurs diminuent ma productivité ?",
    icone: "formes",
  },
];

// Sources citées par l'assistant, en mots simples.
const SOURCES = {
  prediction: null, // la description dit déjà de quelle prédiction il s'agit
  historique_personnel: "Vos prédictions enregistrées",
  jeu_reference: "L'enquête qui a servi à entraîner le modèle",
  jeu_importe: "L'enquête qui a servi à entraîner le modèle",
};

function libelleSource(source) {
  return SOURCES[source.type] ?? source.description;
}

function Symbole({ nom }) {
  const traces = {
    etoile: <path d="M12 3l2.2 6.2L21 12l-6.8 2.8L12 21l-2.2-6.2L3 12l6.8-2.8z" />,
    crayon: <path d="M4 20l4.2-1.1L19 8.1 15.9 5 5.1 15.8 4 20zM14.5 6.4l3.1 3.1" />,
    formes: (
      <>
        <circle cx="8" cy="8" r="3" />
        <path d="M14 6h6v6h-6zM8 14l4 6H4z" />
      </>
    ),
    fleche: <path d="M12 16V8M8 11l4-4 4 4" />,
  };
  return (
    <svg viewBox="0 0 24 24" aria-hidden="true">
      {traces[nom]}
    </svg>
  );
}

export function AssistantPage() {
  const { utilisateur } = useAuth();
  const { route, aller } = useNavigation();
  const historique = useDonnees(() => api.historique(1));
  const predictions = historique.donnees?.elements ?? [];
  const [predictionId, setPredictionId] = useState("");
  const [question, setQuestion] = useState("");
  const [messages, setMessages] = useState([]);
  const [enCours, setEnCours] = useState(false);
  const [erreur, setErreur] = useState(null);
  const prenom = utilisateur?.nom_complet?.split(" ")[0] || "";
  const questionInitiale = useRef(route.params.get("q"));

  async function envoyer(texte) {
    const propre = texte.trim();
    if (!propre || enCours) {
      return;
    }
    setQuestion("");
    setEnCours(true);
    setErreur(null);
    setMessages((courant) => [...courant, { role: "vous", texte: propre }]);
    try {
      const reponse = await api.poserQuestion(propre, predictionId ? Number(predictionId) : null);
      setMessages((courant) => [
        ...courant,
        { role: "assistant", texte: reponse.reponse, sources: reponse.sources, avertissement: reponse.avertissement },
      ]);
    } catch (error) {
      setErreur(error);
    } finally {
      setEnCours(false);
    }
  }

  // Question venue du champ « Poser une question » de l'en-tête : envoyée une fois, puis retirée de l'adresse.
  const envoyerQuestionInitiale = useEffectEvent(() => {
    const texte = questionInitiale.current;
    if (texte) {
      questionInitiale.current = null;
      aller("/assistant", { remplacer: true });
      envoyer(texte);
    }
  });
  useEffect(() => {
    envoyerQuestionInitiale();
  }, []);

  const questions = messages.filter((message) => message.role === "vous");

  return (
    <div className="assistant-ecran">
      <section className="assistant-centre" aria-label="Conversation">
        {historique.donnees && predictions.length === 0 && (
          <p className="avertissement">
            Vous n&apos;avez pas encore de prédiction : l&apos;assistant ne peut pas encore parler de vos résultats.{" "}
            <Lien vers="/predire">Faire une prédiction</Lien>
          </p>
        )}
        {messages.length === 0 ? (
          <div className="assistant-accueil">
            <div className="assistant-marque" aria-hidden="true">
              <Symbole nom="etoile" />
            </div>
            <h2>Bonjour, {prenom}</h2>
            <p>Posez une question sur vos résultats, ou choisissez un raccourci.</p>
            <div className="assistant-raccourcis">
              {RACCOURCIS.map((raccourci) => (
                <button
                  key={raccourci.titre}
                  type="button"
                  className="assistant-raccourci"
                  disabled={enCours}
                  onClick={() => envoyer(raccourci.question)}
                >
                  <span className="assistant-icone">
                    <Symbole nom={raccourci.icone} />
                  </span>
                  <strong>{raccourci.titre}</strong>
                  <span>{raccourci.detail}</span>
                </button>
              ))}
            </div>
          </div>
        ) : (
          <div className="fil assistant-fil" aria-live="polite">
            {messages.map((message, index) => (
              <article key={`${message.role}-${index}`} className={`bulle ${message.role}`}>
                <p className="carte-meta">{message.role === "vous" ? "Vous" : "Assistant"}</p>
                <p className="texte-preserve">{message.texte}</p>
                {message.sources?.length > 0 && (
                  <ul className="sources">
                    {message.sources.map((source) => (
                      <li key={`${source.type}-${source.description}`}>D&apos;après : {libelleSource(source)}</li>
                    ))}
                  </ul>
                )}
                {message.avertissement && <Avertissement>{message.avertissement}</Avertissement>}
              </article>
            ))}
            {enCours && (
              <p className="etat" role="status">
                L&apos;assistant prépare sa réponse…
              </p>
            )}
          </div>
        )}
        <MessageErreur erreur={erreur} />
        <form
          className="assistant-saisie"
          onSubmit={(event) => {
            event.preventDefault();
            envoyer(question);
          }}
        >
          <label className="champ" htmlFor="question">
            <span className="sr">Votre question</span>
            <textarea
              id="question"
              rows={2}
              placeholder="Posez une question sur vos résultats…"
              value={question}
              onChange={(event) => setQuestion(event.target.value)}
              onKeyDown={(event) => {
                if (event.key === "Enter" && !event.shiftKey) {
                  event.preventDefault();
                  envoyer(question);
                }
              }}
            />
          </label>
          <div className="assistant-barre">
            <label className="assistant-choix" htmlFor="prediction-cible">
              Prédiction concernée
              <select id="prediction-cible" value={predictionId} onChange={(event) => setPredictionId(event.target.value)}>
                <option value="">La plus récente</option>
                {predictions.map((element) => (
                  <option key={element.id} value={element.id}>
                    {formaterDate(element.cree_le)} — {formaterNombre(element.score, 1)} / 100
                  </option>
                ))}
              </select>
            </label>
            <button type="submit" className="assistant-envoyer" disabled={enCours || !question.trim()} aria-label="Envoyer la question">
              <Symbole nom="fleche" />
            </button>
          </div>
        </form>
      </section>
      <aside className="assistant-historique" aria-labelledby="titre-questions">
        <h2 id="titre-questions">Vos questions</h2>
        {questions.length === 0 ? (
          <p className="meta">Aucune question pour le moment. Les questions de cette visite s&apos;afficheront ici.</p>
        ) : (
          <ul className="assistant-liste">
            {questions.map((message, index) => (
              <li key={`${message.texte}-${index}`}>
                <strong>{message.texte}</strong>
              </li>
            ))}
          </ul>
        )}
        {messages.length > 0 && (
          <button
            type="button"
            className="assistant-nouveau"
            onClick={() => {
              setMessages([]);
              setErreur(null);
            }}
          >
            Effacer la conversation
          </button>
        )}
      </aside>
    </div>
  );
}
