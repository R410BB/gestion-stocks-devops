
package com.gestionstocks.backend.service;

import com.gestionstocks.backend.entity.Produit;
import com.gestionstocks.backend.entity.MouvementStock;
import com.gestionstocks.backend.entity.TypeMouvement;
import com.gestionstocks.backend.dto.MouvementStockDto;
import com.gestionstocks.backend.repository.MouvementStockRepository;
import com.gestionstocks.backend.repository.ProduitRepository;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.util.List;
import java.time.LocalDateTime;

@Service
@Transactional
public class ProduitService {

    private final ProduitRepository produitRepository;
    private final MouvementStockRepository mouvementStockRepository;

    public ProduitService(ProduitRepository produitRepository,
                          MouvementStockRepository mouvementStockRepository) {
        this.produitRepository = produitRepository;
        this.mouvementStockRepository = mouvementStockRepository;
    }

    public Produit ajouterProduit(Produit produit) {
        if (produitRepository.existsByReference(produit.getReference())) {
            throw new IllegalArgumentException(
                "Un produit avec cette référence existe déjà"
            );
        }
        return produitRepository.save(produit);
    }

    @Transactional(readOnly = true)
    public List<Produit> obtenirTousLesProduits() {
        return produitRepository.findAll();
    }

    @Transactional(readOnly = true)
    public Produit obtenirProduitParId(Long id) {
        return produitRepository.findById(id)
            .orElseThrow(() -> new IllegalArgumentException(
                "Produit introuvable avec l'identifiant : " + id
            ));
    }

    public Produit modifierProduit(Long id, Produit modifications) {
        Produit produit = obtenirProduitParId(id);

        if (!produit.getReference().equals(modifications.getReference())
                && produitRepository.existsByReference(modifications.getReference())) {
            throw new IllegalArgumentException(
                "Cette référence est déjà utilisée"
            );
        }

        produit.setNom(modifications.getNom());
        produit.setReference(modifications.getReference());
        produit.setDescription(modifications.getDescription());
        produit.setPrix(modifications.getPrix());
        produit.setQuantite(modifications.getQuantite());
        produit.setSeuilAlerte(modifications.getSeuilAlerte());

        return produitRepository.save(produit);
    }

    public void supprimerProduit(Long id) {
        Produit produit = obtenirProduitParId(id);
        produitRepository.delete(produit);
    }

    public Produit enregistrerSortieStock(Long id, Integer quantite) {
        if (quantite == null || quantite <= 0) {
            throw new IllegalArgumentException(
                "La quantite retiree doit etre superieure a zero"
            );
        }

        Produit produit = obtenirProduitParId(id);
        if (quantite > produit.getQuantite()) {
            throw new IllegalArgumentException(
                "Stock insuffisant pour effectuer cette sortie"
            );
        }

        produit.setQuantite(produit.getQuantite() - quantite);
        Produit resultat = produitRepository.save(produit);
        mouvementStockRepository.save(new MouvementStock(
                resultat, TypeMouvement.SORTIE, quantite, LocalDateTime.now()));
        return resultat;
    }

    public Produit enregistrerEntreeStock(Long id, Integer quantite) {
        if (quantite == null || quantite <= 0) {
            throw new IllegalArgumentException(
                "La quantite ajoutee doit etre superieure a zero"
            );
        }

        Produit produit = obtenirProduitParId(id);

        produit.setQuantite(
            Math.addExact(produit.getQuantite(), quantite)
        );

        Produit resultat = produitRepository.save(produit);
        mouvementStockRepository.save(new MouvementStock(
                resultat, TypeMouvement.ENTREE, quantite, LocalDateTime.now()));
        return resultat;
    }

    @Transactional(readOnly = true)
    public List<MouvementStockDto> obtenirMouvements(Long id) {
        obtenirProduitParId(id);
        return mouvementStockRepository.findByProduitIdOrderByDateHeureDescIdDesc(id)
                .stream()
                .map(mouvement -> new MouvementStockDto(
                        mouvement.getId(), id, mouvement.getType(),
                        mouvement.getQuantite(), mouvement.getDateHeure()))
                .toList();
    }
}

