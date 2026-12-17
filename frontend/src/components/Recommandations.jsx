import { formaterValeur } from "../lib/nombres";
import { uniteLisible } from "../lib/predictions";
import { Avertissement } from "./Avertissement";

const PRIORITES = { haute: "Priorité haute", moyenne: "Priorité moyenne", basse: "Priorité basse" };

function valeur(nombre, unite) {
  return `${formaterValeur(nombre)} ${uniteLisible(unite)}`.trim();
}

export function Recommandations({ bloc }) {
  if (!bloc) {
    return <p>Cette prédiction n&apos;a pas de conseil enregistré. Une nouvelle prédiction en proposera.</p>;
  }
  const conseils = bloc.recommandations ?? [];
  return (
    <div className="recommandations">
      {bloc.message && <p>{bloc.message}</p>}
      <ul className="cartes">
        {conseils.map((conseil) => (
          <li key={conseil.regle} className={`carte priorite-${conseil.priorite}`}>
            <p className="carte-meta">{PRIORITES[conseil.priorite] ?? conseil.priorite}</p>
            <h3>{conseil.titre}</h3>
            <p>{conseil.conseil}</p>
            <p>
              {conseil.libelle} : {valeur(conseil.valeur_actuelle, conseil.unite)} → objectif{" "}
              {valeur(conseil.valeur_cible, conseil.unite)}
            </p>
            <p className="mention">{conseil.mention}</p>
          </li>
        ))}
      </ul>
      <Avertissement>{bloc.avertissement}</Avertissement>
    </div>
  );
}
