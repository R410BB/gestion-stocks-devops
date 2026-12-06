package com.gestionstocks.backend.controller;

import com.gestionstocks.backend.entity.Produit;
import com.gestionstocks.backend.exception.GlobalExceptionHandler;
import com.gestionstocks.backend.service.ProduitService;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.setup.MockMvcBuilders;

import static org.mockito.Mockito.*;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.patch;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

class ProduitControllerTest {
    private ProduitService service;
    private MockMvc mvc;

    @BeforeEach
    void initialiser() {
        service = mock(ProduitService.class);
        mvc = MockMvcBuilders.standaloneSetup(new ProduitController(service, mock(com.gestionstocks.backend.service.ConsultationService.class)))
                .setControllerAdvice(new GlobalExceptionHandler()).build();
    }

    @Test
    void sortieStock_jsonValide_retourneProduitActualise() throws Exception {
        Produit produit = new Produit();
        produit.setId(1L);
        produit.setQuantite(6);
        when(service.mouvementDto(1L, 4, false, null)).thenReturn(com.gestionstocks.backend.dto.ProduitDto.of(produit));

        mvc.perform(patch("/api/produits/1/sortie-stock")
                .contentType("application/json").content("{\"quantite\":4}"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.quantite").value(6));
        verify(service).mouvementDto(1L, 4, false, null);
    }

    @Test
    void sortieStock_stockInsuffisant_retourneConflit() throws Exception {
        when(service.mouvementDto(1L, 4, false, null))
                .thenThrow(com.gestionstocks.backend.exception.MetierException.conflit("Stock insuffisant pour effectuer cette sortie"));

        mvc.perform(patch("/api/produits/1/sortie-stock")
                .contentType("application/json").content("{\"quantite\":4}"))
                .andExpect(status().isConflict())
                .andExpect(jsonPath("$.message").value("Stock insuffisant pour effectuer cette sortie"));
    }

    @Test
    void sortieStock_quantiteAbsente_retourne400() throws Exception {
        mvc.perform(patch("/api/produits/1/sortie-stock")
                .contentType("application/json").content("{}"))
                .andExpect(status().isBadRequest());
        verifyNoInteractions(service);
    }

    @Test
    void sortieStock_produitIntrouvable_retourne404() throws Exception {
        when(service.mouvementDto(1L, 4, false, null))
                .thenThrow(com.gestionstocks.backend.exception.MetierException.absent("Produit introuvable avec l'identifiant : 1"));

        mvc.perform(patch("/api/produits/1/sortie-stock")
                .contentType("application/json").content("{\"quantite\":4}"))
                .andExpect(status().isNotFound());
    }
    @Test
    void historique_retourneDtoOrdonnesSansEntiteJpa() throws Exception {
        java.time.LocalDateTime date = java.time.LocalDateTime.of(2026, 11, 16, 12, 0);
        when(service.obtenirMouvements(1L)).thenReturn(java.util.List.of(
                new com.gestionstocks.backend.dto.MouvementStockDto(2L, 1L,
                        com.gestionstocks.backend.entity.TypeMouvement.SORTIE, 4, date),
                new com.gestionstocks.backend.dto.MouvementStockDto(1L, 1L,
                        com.gestionstocks.backend.entity.TypeMouvement.ENTREE, 5, date.minusHours(1))));

        mvc.perform(org.springframework.test.web.servlet.request.MockMvcRequestBuilders
                .get("/api/produits/1/mouvements"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.length()").value(2))
                .andExpect(jsonPath("$[0].id").value(2))
                .andExpect(jsonPath("$[0].produitId").value(1))
                .andExpect(jsonPath("$[0].type").value("SORTIE"))
                .andExpect(jsonPath("$[0].quantite").value(4))
                .andExpect(jsonPath("$[0].dateHeure").value("2026-11-16T12:00:00"))
                .andExpect(jsonPath("$[0].produit").doesNotExist())
                .andExpect(jsonPath("$[1].type").value("ENTREE"));
        verify(service).obtenirMouvements(1L);
    }

    @Test
    void historiqueVide_retourneTableauVide() throws Exception {
        when(service.obtenirMouvements(1L)).thenReturn(java.util.List.of());
        mvc.perform(org.springframework.test.web.servlet.request.MockMvcRequestBuilders
                .get("/api/produits/1/mouvements"))
                .andExpect(status().isOk())
                .andExpect(content().json("[]"));
    }

    @Test
    void historiqueProduitAbsent_retourne404() throws Exception {
        when(service.obtenirMouvements(1L)).thenThrow(
                com.gestionstocks.backend.exception.MetierException.absent("Produit introuvable avec l'identifiant : 1"));
        mvc.perform(org.springframework.test.web.servlet.request.MockMvcRequestBuilders
                .get("/api/produits/1/mouvements"))
                .andExpect(status().isNotFound())
                .andExpect(jsonPath("$.message").value("Produit introuvable avec l'identifiant : 1"));
    }
}