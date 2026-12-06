package com.gestionstocks.backend.service;

import com.gestionstocks.backend.dto.MouvementStockDto;
import com.gestionstocks.backend.entity.*;
import com.gestionstocks.backend.repository.*;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.NullSource;
import org.junit.jupiter.params.provider.ValueSource;
import org.mockito.*;
import org.mockito.junit.jupiter.MockitoExtension;
import org.springframework.aop.framework.ProxyFactory;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.TransactionStatus;
import org.springframework.transaction.annotation.AnnotationTransactionAttributeSource;
import org.springframework.transaction.interceptor.TransactionInterceptor;
import java.time.LocalDateTime;
import java.util.*;
import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;

@ExtendWith(MockitoExtension.class)
class MouvementStockServiceTest {
    @Mock ProduitRepository produits;
    @Mock MouvementStockRepository mouvements;
    @InjectMocks ProduitService service;

    @Test
    void entree_enregistreUnMouvementEtAugmenteLeStock() {
        Produit produit = new Produit();
        produit.setQuantite(10);
        when(produits.findByIdForUpdate(1L)).thenReturn(Optional.of(produit));
        when(produits.save(produit)).thenReturn(produit);
        LocalDateTime avant = LocalDateTime.now(java.time.ZoneOffset.UTC);

        assertSame(produit, service.enregistrerEntreeStock(1L, 5));

        assertEquals(15, produit.getQuantite());
        ArgumentCaptor<MouvementStock> captor = ArgumentCaptor.forClass(MouvementStock.class);
        var ordre = inOrder(produits, mouvements);
        ordre.verify(produits).save(produit);
        ordre.verify(mouvements).save(captor.capture());
        MouvementStock mouvement = captor.getValue();
        assertSame(produit, mouvement.getProduit());
        assertEquals(TypeMouvement.ENTREE, mouvement.getType());
        assertEquals(5, mouvement.getQuantite());
        assertFalse(mouvement.getDateHeure().isBefore(avant));
        assertFalse(mouvement.getDateHeure().isAfter(LocalDateTime.now(java.time.ZoneOffset.UTC)));
    }

    @ParameterizedTest
    @NullSource
    @ValueSource(ints = {0, -1})
    void entreeInvalide_aucunMouvement(Integer quantite) {
        assertThrows(IllegalArgumentException.class, () -> service.enregistrerEntreeStock(1L, quantite));
        verifyNoInteractions(produits, mouvements);
    }

    @Test
    void entreeProduitAbsent_aucunMouvement() {
        when(produits.findByIdForUpdate(1L)).thenReturn(Optional.empty());
        assertThrows(IllegalArgumentException.class, () -> service.enregistrerEntreeStock(1L, 1));
        verifyNoInteractions(mouvements);
        verify(produits, never()).save(any());
    }

    @Test
    void entreeDebordement_aucuneModificationNiMouvement() {
        Produit produit = new Produit();
        produit.setQuantite(Integer.MAX_VALUE);
        when(produits.findByIdForUpdate(1L)).thenReturn(Optional.of(produit));
        assertThrows(ArithmeticException.class, () -> service.enregistrerEntreeStock(1L, 1));
        assertEquals(Integer.MAX_VALUE, produit.getQuantite());
        verifyNoInteractions(mouvements);
        verify(produits, never()).save(any());
    }

    @Test
    void historique_retourneDesDtoDansOrdreDuRepository() {
        Produit produit = new Produit();
        produit.setId(1L);
        LocalDateTime maintenant = LocalDateTime.now(java.time.ZoneOffset.UTC);
        when(produits.findById(1L)).thenReturn(Optional.of(produit));
        when(mouvements.findByProduitIdOrderByDateHeureDescIdDesc(1L)).thenReturn(List.of(
                new MouvementStock(produit, TypeMouvement.SORTIE, 4, maintenant),
                new MouvementStock(produit, TypeMouvement.ENTREE, 5, maintenant.minusHours(1))));

        List<MouvementStockDto> resultat = service.obtenirMouvements(1L);

        assertEquals(2, resultat.size());
        assertEquals(new MouvementStockDto(null, 1L, TypeMouvement.SORTIE, 4, maintenant), resultat.get(0));
        assertEquals(TypeMouvement.ENTREE, resultat.get(1).type());
        verify(mouvements).findByProduitIdOrderByDateHeureDescIdDesc(1L);
    }

    @Test
    void historiqueVide_retourneListeVide() {
        when(produits.findById(1L)).thenReturn(Optional.of(new Produit()));
        when(mouvements.findByProduitIdOrderByDateHeureDescIdDesc(1L)).thenReturn(List.of());
        assertTrue(service.obtenirMouvements(1L).isEmpty());
    }

    @Test
    void historiqueProduitAbsent_refuse() {
        when(produits.findById(1L)).thenReturn(Optional.empty());
        assertThrows(IllegalArgumentException.class, () -> service.obtenirMouvements(1L));
        verifyNoInteractions(mouvements);
    }

    @ParameterizedTest
    @ValueSource(booleans = {true, false})
    void echecMouvement_declencheRollbackDeLaTransaction(boolean entree) {
        Produit produit = new Produit();
        produit.setQuantite(10);
        when(produits.findByIdForUpdate(1L)).thenReturn(Optional.of(produit));
        when(produits.save(produit)).thenReturn(produit);
        when(mouvements.save(any())).thenThrow(new IllegalStateException("Echec enregistrement"));
        PlatformTransactionManager transactions = mock(PlatformTransactionManager.class);
        TransactionStatus statut = mock(TransactionStatus.class);
        when(transactions.getTransaction(any())).thenReturn(statut);
        ProxyFactory factory = new ProxyFactory(service);
        factory.addAdvice(new TransactionInterceptor(transactions, new AnnotationTransactionAttributeSource()));
        ProduitService proxy = (ProduitService) factory.getProxy();

        assertThrows(IllegalStateException.class, () -> {
            if (entree) proxy.enregistrerEntreeStock(1L, 4);
            else proxy.enregistrerSortieStock(1L, 4);
        });

        verify(transactions).rollback(statut);
        verify(transactions, never()).commit(any());
    }
}