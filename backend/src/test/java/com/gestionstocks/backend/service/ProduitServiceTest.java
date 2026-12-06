
package com.gestionstocks.backend.service;

import com.gestionstocks.backend.entity.Produit;
import com.gestionstocks.backend.repository.ProduitRepository;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.InjectMocks;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import java.math.BigDecimal;
import java.util.Optional;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.NullSource;
import org.junit.jupiter.params.provider.ValueSource;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;

@ExtendWith(MockitoExtension.class)
class ProduitServiceTest {

    @Mock
    private ProduitRepository produitRepository;

    @Mock
    private com.gestionstocks.backend.repository.MouvementStockRepository mouvementStockRepository;

    @InjectMocks
    private ProduitService produitService;

    @ParameterizedTest
    @ValueSource(ints = {4, 10})
    void enregistrerSortieStock_stockSuffisant_quantiteDiminuee(int quantite) {
        Produit produit = new Produit();
        produit.setQuantite(10);
        when(produitRepository.findByIdForUpdate(1L)).thenReturn(Optional.of(produit));
        when(produitRepository.save(produit)).thenReturn(produit);

        Produit resultat = produitService.enregistrerSortieStock(1L, quantite);

        assertSame(produit, resultat);
        assertEquals(10 - quantite, resultat.getQuantite());
        org.mockito.ArgumentCaptor<com.gestionstocks.backend.entity.MouvementStock> captor =
                org.mockito.ArgumentCaptor.forClass(com.gestionstocks.backend.entity.MouvementStock.class);
        verify(mouvementStockRepository).save(captor.capture());
        assertSame(produit, captor.getValue().getProduit());
        assertEquals(com.gestionstocks.backend.entity.TypeMouvement.SORTIE, captor.getValue().getType());
        assertEquals(quantite, captor.getValue().getQuantite());
        assertNotNull(captor.getValue().getDateHeure());
        verify(produitRepository).save(produit);
    }

    @ParameterizedTest
    @NullSource
    @ValueSource(ints = {0, -1, Integer.MIN_VALUE})
    void enregistrerSortieStock_quantiteInvalide_exceptionLevee(Integer quantite) {
        IllegalArgumentException exception = assertThrows(IllegalArgumentException.class,
                () -> produitService.enregistrerSortieStock(1L, quantite));

        assertEquals("La quantite retiree doit etre superieure a zero", exception.getMessage());
        verifyNoInteractions(produitRepository, mouvementStockRepository);
    }

    @ParameterizedTest
    @ValueSource(ints = {0, 3})
    void enregistrerSortieStock_stockInsuffisant_aucuneModification(int stock) {
        Produit produit = new Produit();
        produit.setQuantite(stock);
        when(produitRepository.findByIdForUpdate(1L)).thenReturn(Optional.of(produit));

        IllegalArgumentException exception = assertThrows(IllegalArgumentException.class,
                () -> produitService.enregistrerSortieStock(1L, 4));

        assertEquals("Stock insuffisant pour effectuer cette sortie", exception.getMessage());
        assertEquals(stock, produit.getQuantite());
        verify(produitRepository, never()).save(any(Produit.class));
        verifyNoInteractions(mouvementStockRepository);
    }

    @Test
    void enregistrerSortieStock_produitIntrouvable_exceptionLevee() {
        when(produitRepository.findByIdForUpdate(1L)).thenReturn(Optional.empty());

        IllegalArgumentException exception = assertThrows(IllegalArgumentException.class,
                () -> produitService.enregistrerSortieStock(1L, 4));

        assertEquals("Produit introuvable avec l'identifiant : 1", exception.getMessage());
        verify(produitRepository, never()).save(any(Produit.class));
        verifyNoInteractions(mouvementStockRepository);
    }

    @Test
    void ajouterProduit_referenceUnique_produitEnregistre() {

        // ARRANGE : préparer un produit
        Produit produit = new Produit();
        produit.setNom("Clavier Logitech");
        produit.setReference("CLAV-001");
        produit.setPrix(new BigDecimal("250.00"));
        produit.setQuantite(10);
        produit.setSeuilAlerte(3);

        // Simuler le comportement du repository
        when(produitRepository.existsByReference("CLAV-001"))
                .thenReturn(false);

        when(produitRepository.save(produit))
                .thenReturn(produit);

        // ACT : appeler la méthode à tester
        Produit resultat = produitService.ajouterProduit(produit);

        // ASSERT : vérifier le résultat
        assertNotNull(resultat);
        assertEquals("CLAV-001", resultat.getReference());
        assertEquals("Clavier Logitech", resultat.getNom());

        verify(produitRepository).save(produit);
    }


@Test
void ajouterProduit_referenceDupliquee_exceptionLevee() {

    // ARRANGE : créer un produit
    Produit produit = new Produit();
    produit.setNom("Clavier Logitech");
    produit.setReference("CLAV-001");

    // Simuler une référence déjà présente
    when(produitRepository.existsByReference("CLAV-001"))
            .thenReturn(true);

    // ACT + ASSERT : vérifier que l'ajout est refusé
    IllegalArgumentException exception = assertThrows(
            IllegalArgumentException.class,
            () -> produitService.ajouterProduit(produit)
    );

    assertEquals(
            "Un produit avec cette référence existe déjà",
            exception.getMessage()
    );

    // Vérifier qu'aucun enregistrement n'a été effectué
    verify(produitRepository, never()).save(any(Produit.class));
        verifyNoInteractions(mouvementStockRepository);
}
}
