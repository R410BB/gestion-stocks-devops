package com.gestionstocks.backend.service;

import com.gestionstocks.backend.entity.*;
import com.gestionstocks.backend.dto.*;
import com.gestionstocks.backend.repository.*;
import com.gestionstocks.backend.exception.MetierException;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.data.domain.*;
import org.springframework.data.jpa.domain.Specification;
import java.time.*;
import java.util.*;

@Service
@Transactional(readOnly=true)
public class ConsultationService {
    private final ProduitRepository produits;
    private final MouvementStockRepository mouvements;
    private final org.springframework.jdbc.core.JdbcTemplate jdbc;
    public ConsultationService(ProduitRepository p,MouvementStockRepository m,org.springframework.jdbc.core.JdbcTemplate jdbc) {
        produits=p; mouvements=m; this.jdbc=jdbc;
    }
    public record PageDto<T>(List<T> content,long totalElements,int totalPages,int number,int size) {
        static <T> PageDto<T> of(Page<T> p) { return new PageDto<>(p.getContent(),p.getTotalElements(),p.getTotalPages(),p.getNumber(),p.getSize()); }
    }
    public Pageable page(int page,int size,String sort,String direction,Set<String> permis) {
        if(page<0 || size<1 || size>100 || !permis.contains(sort) || !Set.of("asc","desc").contains(direction))
            throw MetierException.invalide("Pagination ou tri invalide");
        return PageRequest.of(page,size,Sort.by(Sort.Direction.fromString(direction),sort).and(Sort.by("id")));
    }
    public PageDto<ProduitDto> produits(String q,Long categorie,String statut,boolean archives,int page,int size,String sort,String direction) {
        return PageDto.of(produits.findAll(filtreProduits(q,categorie,statut,archives),
            page(page,size,sort,direction,Set.of("nom","reference","prix","quantite","id"))).map(ProduitDto::of));
    }
    private Specification<Produit> filtreProduits(String q,Long categorie,String statut,boolean archives) {
        return (r,query,b)-> {
            List<jakarta.persistence.criteria.Predicate> p=new ArrayList<>();
            p.add(b.equal(r.get("archive"),archives));
            if(q!=null&&!q.isBlank()) {
                String s="%"+q.trim().toLowerCase(Locale.ROOT).replace("\\","\\\\").replace("%","\\%").replace("_","\\_")+"%";
                p.add(b.or(b.like(b.lower(r.get("nom")),s,'\\'),b.like(b.lower(r.get("reference")),s,'\\')));
            }
            if(categorie!=null) p.add(b.equal(r.get("categorie").get("id"),categorie));
            if(statut!=null&&!statut.isBlank()) switch(statut) {
                case "RUPTURE" -> p.add(b.equal(r.get("quantite"),0));
                case "FAIBLE" -> p.add(b.and(b.gt(r.get("quantite"),0),b.le(r.get("quantite"),r.get("seuilAlerte"))));
                case "DISPONIBLE" -> p.add(b.gt(r.get("quantite"),r.get("seuilAlerte")));
                default -> throw MetierException.invalide("Statut invalide");
            }
            return b.and(p.toArray(jakarta.persistence.criteria.Predicate[]::new));
        };
    }
    public PageDto<MouvementStockDto> mouvements(Long produit,TypeMouvement type,LocalDate debut,LocalDate fin,int page,int size) {
        if(page<0 || size<1 || size>100) throw MetierException.invalide("Pagination invalide");
        return PageDto.of(mouvements.findAll(filtreMouvements(produit,type,debut,fin),
            PageRequest.of(Math.max(page,0),Math.max(1,Math.min(size,100)),Sort.by(Sort.Direction.DESC,"dateHeure","id"))).map(MouvementStockDto::of));
    }
    private Specification<MouvementStock> filtreMouvements(Long produit,TypeMouvement type,LocalDate debut,LocalDate fin) {
        if(debut!=null&&fin!=null&&debut.isAfter(fin)) throw MetierException.invalide("La date de début doit précéder la date de fin");
        return (r,q,b)-> {
            List<jakarta.persistence.criteria.Predicate> p=new ArrayList<>();
            if(produit!=null)p.add(b.equal(r.get("produit").get("id"),produit));
            if(type!=null)p.add(b.equal(r.get("type"),type));
            if(debut!=null)p.add(b.greaterThanOrEqualTo(r.get("dateHeure"),debut.atStartOfDay()));
            if(fin!=null)p.add(b.lessThan(r.get("dateHeure"),fin.plusDays(1).atStartOfDay()));
            return b.and(p.toArray(jakarta.persistence.criteria.Predicate[]::new));
        };
    }
    public Map<String,Object> dashboard() {
        Map<String,Object> resultat=new LinkedHashMap<>(jdbc.queryForMap("""
            SELECT COUNT(*) AS produits, COALESCE(SUM(quantite),0) AS quantite,
            COALESCE(SUM(prix*quantite),0) AS valeur,
            COUNT(*) FILTER (WHERE quantite>0 AND quantite<=seuil_alerte) AS faibles,
            COUNT(*) FILTER (WHERE quantite=0) AS ruptures FROM produits WHERE NOT archive
            """));
        resultat.put("categories",jdbc.queryForList("""
            SELECT COALESCE(c.nom,'Sans catégorie') AS nom, COUNT(*) AS produits, SUM(p.quantite) AS quantite
            FROM produits p LEFT JOIN categories c ON c.id=p.categorie_id WHERE NOT p.archive GROUP BY c.id,c.nom ORDER BY produits DESC
            """));
        resultat.put("flux",jdbc.queryForList("""
            SELECT to_char(date_heure,'YYYY-MM-DD') AS jour,
            COALESCE(SUM(quantite) FILTER (WHERE type='ENTREE'),0) AS entrees,
            COALESCE(SUM(quantite) FILTER (WHERE type='SORTIE'),0) AS sorties
            FROM mouvements_stock WHERE type IN ('ENTREE','SORTIE') AND date_heure>=((CURRENT_TIMESTAMP AT TIME ZONE 'UTC')::date-INTERVAL '13 days')
            GROUP BY jour ORDER BY jour
            """));
        resultat.put("derniers",mouvements(null,null,null,null,0,6).content());
        return resultat;
    }
    public String exportProduits(String q,Long categorie,String statut,boolean archives) {
        var spec=filtreProduits(q,categorie,statut,archives);
        if(produits.count(spec)>10000) throw MetierException.invalide("Export limité à 10 000 lignes. Affinez les filtres.");
        StringBuilder csv=new StringBuilder("\ufeffRéférence;Nom;Catégorie;Prix;Quantité;Seuil;Archivé\r\n");
        produits.findAll(spec,Sort.by("nom","id")).forEach(p->ligne(csv,p.getReference(),p.getNom(),
            p.getCategorie()==null?"":p.getCategorie().getNom(),p.getPrix(),p.getQuantite(),p.getSeuilAlerte(),p.isArchive()));
        return csv.toString();
    }
    public String exportMouvements(Long produit,TypeMouvement type,LocalDate debut,LocalDate fin) {
        var spec=filtreMouvements(produit,type,debut,fin);
        if(mouvements.count(spec)>10000) throw MetierException.invalide("Export limité à 10 000 lignes. Affinez les filtres.");
        StringBuilder csv=new StringBuilder("\ufeffDate UTC;Référence;Produit;Type;Quantité;Avant;Après;Auteur;Motif\r\n");
        mouvements.findAll(spec,Sort.by(Sort.Direction.DESC,"dateHeure","id")).forEach(m->ligne(csv,m.getDateHeure(),
            m.getProduitReference(),m.getProduitNom(),m.getType(),m.getQuantite(),m.getQuantiteAvant(),
            m.getQuantiteApres(),m.getAuteur(),m.getMotif()));
        return csv.toString();
    }
    public static String cellule(Object valeur) {
        String s=valeur==null?"":valeur.toString();
        String prefix=s.stripLeading();
        if((!prefix.isEmpty() && "=+-@".indexOf(prefix.charAt(0))>=0) || s.startsWith("\t") || s.startsWith("\r") || s.startsWith("\n"))s="'"+s;
        return "\"" + s.replace("\"","\"\"") + "\"";
    }
    private static void ligne(StringBuilder csv,Object... valeurs) {
        csv.append(String.join(";",Arrays.stream(valeurs).map(ConsultationService::cellule).toList())).append("\r\n");
    }
}
