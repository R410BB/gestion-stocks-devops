package com.gestionstocks.backend.entity;

import jakarta.persistence.*;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Positive;
import java.time.LocalDateTime;

@Entity
@Table(name = "mouvements_stock")
public class MouvementStock {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    // Conserver les mouvements si un produit est supprime, sans bloquer le CRUD existant.
    @org.hibernate.annotations.OnDelete(action = org.hibernate.annotations.OnDeleteAction.SET_NULL)
    @ManyToOne(fetch = FetchType.LAZY)
    @JoinColumn(name = "produit_id")
    private Produit produit;

    @NotNull
    @Enumerated(EnumType.STRING)
    @Column(nullable = false)
    private TypeMouvement type;

    @NotNull
    @Positive
    @Column(nullable = false)
    private Integer quantite;

    @NotNull
    @Column(nullable = false)
    private LocalDateTime dateHeure;

    protected MouvementStock() {
    }

    public MouvementStock(Produit produit, TypeMouvement type, Integer quantite,
                          LocalDateTime dateHeure) {
        this.produit = produit;
        this.type = type;
        this.quantite = quantite;
        this.dateHeure = dateHeure;
    }

    public Long getId() { return id; }
    public Produit getProduit() { return produit; }
    public TypeMouvement getType() { return type; }
    public Integer getQuantite() { return quantite; }
    public LocalDateTime getDateHeure() { return dateHeure; }
}
