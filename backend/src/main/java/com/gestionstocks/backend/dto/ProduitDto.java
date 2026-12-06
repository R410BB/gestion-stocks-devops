package com.gestionstocks.backend.dto;
import com.gestionstocks.backend.entity.Produit;
import java.math.BigDecimal;
public record ProduitDto(Long id, String nom, String reference, String description, BigDecimal prix,
                         Integer quantite, Integer seuilAlerte, Long categorieId, String categorieNom,
                         Long version, boolean archive) {
    public static ProduitDto of(Produit p) {
        return new ProduitDto(p.getId(), p.getNom(), p.getReference(), p.getDescription(), p.getPrix(),
            p.getQuantite(), p.getSeuilAlerte(), p.getCategorie()==null?null:p.getCategorie().getId(),
            p.getCategorie()==null?null:p.getCategorie().getNom(), p.getVersion(), p.isArchive());
    }
}
