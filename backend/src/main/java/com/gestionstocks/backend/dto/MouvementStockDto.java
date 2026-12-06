package com.gestionstocks.backend.dto;

import com.gestionstocks.backend.entity.TypeMouvement;
import java.time.LocalDateTime;

public record MouvementStockDto(Long id, Long produitId, TypeMouvement type,
                                Integer quantite, LocalDateTime dateHeure, Integer quantiteAvant,
                                Integer quantiteApres, String motif, String auteur,
                                String produitNom, String produitReference) {
    public MouvementStockDto(Long id, Long produitId, TypeMouvement type, Integer quantite, LocalDateTime date) {
        this(id, produitId, type, quantite, date, null, null, null, null, null, null);
    }
    public static MouvementStockDto of(com.gestionstocks.backend.entity.MouvementStock m) {
        return new MouvementStockDto(m.getId(), m.getProduit()==null?null:m.getProduit().getId(),
            m.getType(), m.getQuantite(), m.getDateHeure(), m.getQuantiteAvant(), m.getQuantiteApres(),
            m.getMotif(), m.getAuteur(), m.getProduitNom(), m.getProduitReference());
    }
}
