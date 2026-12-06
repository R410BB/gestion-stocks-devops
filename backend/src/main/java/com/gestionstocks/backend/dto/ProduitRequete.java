package com.gestionstocks.backend.dto;
import jakarta.validation.constraints.*;
import java.math.BigDecimal;
import com.gestionstocks.backend.entity.Produit;
public record ProduitRequete(
 @NotBlank @Size(max=255) String nom, @NotBlank @Size(max=255) String reference,
 @Size(max=1000) String description,
 @NotNull @DecimalMin("0") @Digits(integer=10, fraction=2) BigDecimal prix,
 @NotNull @Min(0) Integer quantite, @NotNull @Min(0) Integer seuilAlerte,
 Long categorieId, Long version, @Size(max=500) String motif) {
    public Produit toEntity() {
        Produit p = new Produit();
        p.setNom(nom.trim()); p.setReference(reference.trim()); p.setDescription(description);
        p.setPrix(prix); p.setQuantite(quantite); p.setSeuilAlerte(seuilAlerte); return p;
    }
}
