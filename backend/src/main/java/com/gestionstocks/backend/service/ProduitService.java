package com.gestionstocks.backend.service;

import com.gestionstocks.backend.entity.*;
import com.gestionstocks.backend.dto.*;
import com.gestionstocks.backend.repository.*;
import com.gestionstocks.backend.exception.MetierException;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.security.core.context.SecurityContextHolder;
import java.time.*;
import java.util.*;

@Service
@Transactional
public class ProduitService {
    private final ProduitRepository produitRepository;
    private final MouvementStockRepository mouvementStockRepository;
    private final CategorieRepository categories;
    public ProduitService(ProduitRepository produits, MouvementStockRepository mouvements, CategorieRepository categories) {
        this.produitRepository=produits; this.mouvementStockRepository=mouvements; this.categories=categories;
    }
    public Produit ajouterProduit(Produit produit) {
        if (produit.getId()!=null) throw MetierException.invalide("Un nouveau produit ne doit pas avoir d'identifiant");
        if (produitRepository.existsByReference(produit.getReference()))
            throw MetierException.conflit("Un produit avec cette référence existe déjà");
        Produit resultat=produitRepository.save(produit);
        if (resultat.getQuantite()>0) tracer(resultat, TypeMouvement.INITIAL, 0, resultat.getQuantite(), "Stock initial");
        return resultat;
    }
    public ProduitDto creer(ProduitRequete r) {
        Produit p=r.toEntity(); p.setCategorie(categorie(r.categorieId()));
        return ProduitDto.of(ajouterProduit(p));
    }
    public ProduitDto modifier(Long id, ProduitRequete r) {
        Produit p=verrouiller(id);
        if (r.version()==null || !Objects.equals(p.getVersion(),r.version()))
            throw MetierException.conflit("Ce produit a changé. Actualisez avant de le modifier.");
        if (p.getQuantite().intValue()!=r.quantite() && (r.motif()==null || r.motif().isBlank()))
            throw MetierException.invalide("Un motif est obligatoire pour ajuster le stock");
        modifierChamps(p,r.toEntity(),r.motif());
        p.setCategorie(categorie(r.categorieId()));
        produitRepository.flush();
        return ProduitDto.of(p);
    }
    private Categorie categorie(Long id) {
        return id==null?null:categories.findById(id).orElseThrow(()->MetierException.absent("Catégorie introuvable"));
    }
    @Transactional(readOnly=true)
    public List<Produit> obtenirTousLesProduits() {
        return produitRepository.findAll().stream().filter(p->!p.isArchive()).toList();
    }
    @Transactional(readOnly=true)
    public Produit obtenirProduitParId(Long id) {
        return produitRepository.findById(id).orElseThrow(()->absent(id));
    }
    private MetierException absent(Long id) {
        return MetierException.absent("Produit introuvable avec l'identifiant : "+id);
    }
    private Produit verrouiller(Long id) {
        Produit p=produitRepository.findByIdForUpdate(id).orElseThrow(()->absent(id));
        if (p.isArchive()) throw MetierException.conflit("Ce produit est archivé");
        return p;
    }
    public Produit modifierProduit(Long id, Produit modifications) {
        Produit p=verrouiller(id);
        modifierChamps(p,modifications,"Correction de stock");
        return produitRepository.save(p);
    }
    private void modifierChamps(Produit p, Produit m, String motif) {
        if (!p.getReference().equals(m.getReference()) && produitRepository.existsByReference(m.getReference()))
            throw MetierException.conflit("Cette référence est déjà utilisée");
        int avant=p.getQuantite();
        p.setNom(m.getNom()); p.setReference(m.getReference()); p.setDescription(m.getDescription());
        p.setPrix(m.getPrix()); p.setSeuilAlerte(m.getSeuilAlerte()); p.setQuantite(m.getQuantite());
        if (avant!=p.getQuantite()) tracer(p,TypeMouvement.AJUSTEMENT,avant,p.getQuantite(),motif);
    }
    public void supprimerProduit(Long id) { verrouiller(id).setArchive(true); }
    public Produit enregistrerSortieStock(Long id,Integer quantite) { return mouvement(id,quantite,false,null); }
    public Produit enregistrerEntreeStock(Long id,Integer quantite) { return mouvement(id,quantite,true,null); }
    public ProduitDto mouvementDto(Long id, Integer q, boolean entree, String motif) {
        Produit p=mouvement(id,q,entree,motif); produitRepository.flush(); return ProduitDto.of(p);
    }
    private Produit mouvement(Long id,Integer q,boolean entree,String motif) {
        if(q==null || q<=0) throw MetierException.invalide(entree?
            "La quantite ajoutee doit etre superieure a zero":"La quantite retiree doit etre superieure a zero");
        Produit p=verrouiller(id);
        int avant=p.getQuantite();
        if(!entree && q>avant) throw MetierException.conflit("Stock insuffisant pour effectuer cette sortie");
        int apres=entree?Math.addExact(avant,q):avant-q;
        p.setQuantite(apres);
        Produit resultat=produitRepository.save(p);
        tracer(resultat,entree?TypeMouvement.ENTREE:TypeMouvement.SORTIE,avant,apres,motif);
        return resultat;
    }
    private void tracer(Produit p,TypeMouvement type,int avant,int apres,String motif) {
        var auth=SecurityContextHolder.getContext().getAuthentication();
        String auteur=auth!=null && auth.isAuthenticated() && !"anonymousUser".equals(auth.getName())?auth.getName():null;
        mouvementStockRepository.save(new MouvementStock(p,type,Math.abs(apres-avant),avant,apres,
            motif==null||motif.isBlank()?null:motif.trim(),auteur,LocalDateTime.now(ZoneOffset.UTC)));
    }
    @Transactional(readOnly=true)
    public List<MouvementStockDto> obtenirMouvements(Long id) {
        obtenirProduitParId(id);
        return mouvementStockRepository.findByProduitIdOrderByDateHeureDescIdDesc(id).stream().map(MouvementStockDto::of).toList();
    }
}
