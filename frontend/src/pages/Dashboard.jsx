import { useResource } from '../services/useResource'
import { Loading, Alert, Empty, Icon } from '../components/ui'
import MouvementsTable from '../components/MouvementsTable'
import { monnaie, nombre } from '../format'

export default function Dashboard({ revision }) {
  const { data, loading, error } = useResource('/api/dashboard', revision)
  if (loading) return <Loading />
  if (error) return <Alert>{error}</Alert>
  const stats = [
    ['Produits actifs', nombre(data.produits), 'Références au catalogue', 'stock'],
    ['Unités en stock', nombre(data.quantite), 'Quantité totale disponible', 'mouvements'],
    ['Valeur du stock', monnaie(data.valeur), 'Valorisation au prix catalogue', 'dashboard'],
    ['À surveiller', nombre(Number(data.faibles) + Number(data.ruptures)), data.faibles + ' faibles · ' + data.ruptures + ' ruptures', 'shield'],
  ]
  const max = Math.max(1, ...data.flux.flatMap(f => [Number(f.entrees), Number(f.sorties)]))
  const total = Math.max(1, data.categories.reduce((s, c) => s + Number(c.produits), 0))
  return <>
    <div className="stats-grid">{stats.map(([label, value, detail, icon]) => <article className="stat-card" key={label}>
      <div className="stat-top"><span>{label}</span><Icon name={icon} /></div><strong className={label === 'Valeur du stock' ? 'stat-money' : undefined}>{value}</strong><small>{detail}</small>
    </article>)}</div>
    <div className="charts-grid">
      <section className="card"><div className="card-heading"><div><h2>Les mouvements de stock</h2><p>Entrées et sorties · 14 derniers jours (UTC)</p></div><span className="live-dot">Données réelles</span></div>
        <div className="legend"><span><i className="dot blue" />Entrées</span><span><i className="dot teal" />Sorties</span></div>
        {!data.flux.length ? <Empty>Aucun mouvement sur cette période.</Empty> : <div className="bar-chart" role="img" aria-label="Entrées et sorties par jour, valeurs détaillées ci-dessous">
          {data.flux.map(f => <div className="bar-group" key={f.jour}><div className="bars">
            <div className="bar blue" style={{ height: (Number(f.entrees) / max * 100) + '%' }} title={nombre(f.entrees) + ' entrées'} />
            <div className="bar teal" style={{ height: (Number(f.sorties) / max * 100) + '%' }} title={nombre(f.sorties) + ' sorties'} />
          </div><small>{f.jour.slice(5).split('-').reverse().join('/')}</small><span className="sr-only">{f.entrees} entrées, {f.sorties} sorties</span></div>)}
        </div>}
        {!!data.flux.length && <details className="chart-details"><summary>Consulter les valeurs du graphique</summary><table><thead><tr><th>Jour</th><th>Entrées</th><th>Sorties</th></tr></thead><tbody>{data.flux.map(f => <tr key={f.jour}><td>{f.jour}</td><td>{nombre(f.entrees)}</td><td>{nombre(f.sorties)}</td></tr>)}</tbody></table></details>}
      </section>
      <section className="card"><div className="card-heading"><div><h2>Par catégorie</h2><p>Répartition des références actives</p></div></div>
        {!data.categories.length ? <Empty>Aucune catégorie à afficher.</Empty> : <div className="category-chart">{data.categories.map((c, i) => <div key={c.nom}>
          <div className="category-label"><span><i className={'dot tone-' + i % 4} />{c.nom}</span><strong>{nombre(c.produits)}</strong></div>
          <div className="progress-track"><div className={'tone-' + i % 4} style={{ width: Number(c.produits) / total * 100 + '%' }} /></div>
          <small>{nombre(c.quantite)} unité(s)</small>
        </div>)}</div>}
      </section>
    </div>
    <section className="card"><div className="card-heading"><div><h2>Derniers mouvements</h2><p>Une vue sur les dernières opérations</p></div><a className="text-link" href="#mouvements">Tout consulter <Icon name="arrow" size={16} /></a></div><MouvementsTable mouvements={data.derniers} /></section>
  </>
}
