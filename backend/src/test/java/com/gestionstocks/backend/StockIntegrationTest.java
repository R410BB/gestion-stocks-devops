package com.gestionstocks.backend;
import com.gestionstocks.backend.entity.*;
import com.gestionstocks.backend.dto.*;
import com.gestionstocks.backend.service.*;
import com.gestionstocks.backend.repository.*;
import com.gestionstocks.backend.exception.MetierException;
import org.junit.jupiter.api.*;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.postgresql.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import java.math.BigDecimal;
import java.util.concurrent.*;
import static org.junit.jupiter.api.Assertions.*;

@org.springframework.test.annotation.DirtiesContext(classMode=org.springframework.test.annotation.DirtiesContext.ClassMode.AFTER_CLASS)
@SpringBootTest @ActiveProfiles("test") @Testcontainers
class StockIntegrationTest {
    @Container static final PostgreSQLContainer postgres=new PostgreSQLContainer("postgres:17-alpine");
    @DynamicPropertySource static void database(DynamicPropertyRegistry r){
        r.add("spring.datasource.url",postgres::getJdbcUrl);r.add("spring.datasource.username",postgres::getUsername);r.add("spring.datasource.password",postgres::getPassword);
    }
    @Autowired ProduitService service;
    @Autowired ProduitRepository produits;
    @Autowired MouvementStockRepository mouvements;
    @Autowired ConsultationService consultation;
    private ProduitDto creer(int stock){
        return service.creer(new ProduitRequete("Clavier","TEST-"+java.util.UUID.randomUUID(),"",new BigDecimal("10.00"),stock,3,null,null,null));
    }
    @Test void sortiesConcurrentes_nePeuventPasSurvendre() throws Exception {
        var p=creer(10);var depart=new CountDownLatch(1);var pool=Executors.newFixedThreadPool(2);
        Callable<Boolean> sortie=()->{depart.await();try{service.enregistrerSortieStock(p.id(),7);return true;}catch(MetierException e){return false;}};
        try {
            var a=pool.submit(sortie);var b=pool.submit(sortie);depart.countDown();
            assertNotEquals(a.get(15,TimeUnit.SECONDS),b.get(15,TimeUnit.SECONDS));
            assertEquals(3,service.obtenirProduitParId(p.id()).getQuantite());
            assertEquals(2,service.obtenirMouvements(p.id()).size());
        } finally {pool.shutdownNow();}
    }
    @Test void archivage_preserveIdentiteEtHistorique() {
        var p=creer(8);service.enregistrerSortieStock(p.id(),2);service.supprimerProduit(p.id());
        assertTrue(service.obtenirProduitParId(p.id()).isArchive());
        var historique=service.obtenirMouvements(p.id());
        assertEquals(2,historique.size());assertEquals(p.reference(),historique.get(0).produitReference());
        assertThrows(MetierException.class,()->service.enregistrerEntreeStock(p.id(),1));
    }
    @Test void ajustement_traceAvantApresEtRefuseVersionObsolete() {
        var p=creer(8);
        var r=new ProduitRequete(p.nom(),p.reference(),"",p.prix(),12,3,null,p.version(),"Inventaire physique");
        var modifie=service.modifier(p.id(),r);
        var m=service.obtenirMouvements(p.id()).get(0);
        assertEquals(TypeMouvement.AJUSTEMENT,m.type());assertEquals(8,m.quantiteAvant());assertEquals(12,m.quantiteApres());
        assertTrue(modifie.version()>p.version());assertThrows(MetierException.class,()->service.modifier(p.id(),r));
    }
    @Test void initialZero_neFabriquePasDeMouvement(){
        var p=creer(0);assertTrue(service.obtenirMouvements(p.id()).isEmpty());
    }
    @Test void depassement_neChangeNiStockNiHistorique(){
        var p=creer(Integer.MAX_VALUE);
        assertThrows(ArithmeticException.class,()->service.enregistrerEntreeStock(p.id(),1));
        assertEquals(Integer.MAX_VALUE,service.obtenirProduitParId(p.id()).getQuantite());
        assertEquals(1,service.obtenirMouvements(p.id()).size());
    }
    @Test void filtresEtStatistiquesUtilisentLaBase(){
        var p=creer(5);
        assertEquals(1,consultation.produits(p.reference(),null,"",false,0,15,"nom","asc").totalElements());
        assertTrue(((Number)consultation.dashboard().get("produits")).longValue()>0);
        assertTrue(consultation.exportProduits(p.reference(),null,"",false).contains(p.reference()));
    }

    @Autowired org.springframework.jdbc.core.JdbcTemplate jdbc;
    @Test void echecInsertionMouvement_annuleLeStockDansPostgres() {
        var p=creer(9);
        jdbc.execute("CREATE FUNCTION refuser_test() RETURNS trigger LANGUAGE plpgsql AS $$ BEGIN IF NEW.motif='TEST_ROLLBACK' THEN RAISE EXCEPTION 'echec volontaire'; END IF; RETURN NEW; END $$");
        jdbc.execute("CREATE TRIGGER refuser_test BEFORE INSERT ON mouvements_stock FOR EACH ROW EXECUTE FUNCTION refuser_test()");
        try {
            assertThrows(RuntimeException.class,()->service.mouvementDto(p.id(),3,false,"TEST_ROLLBACK"));
            assertEquals(9,service.obtenirProduitParId(p.id()).getQuantite());
            assertEquals(1,service.obtenirMouvements(p.id()).size());
        } finally {
            jdbc.execute("DROP TRIGGER refuser_test ON mouvements_stock");
            jdbc.execute("DROP FUNCTION refuser_test()");
        }
    }
    @Test void entreesConcurrentes_nePerdentAucuneUnite() throws Exception {
        var p=creer(0);var depart=new CountDownLatch(1);var pool=Executors.newFixedThreadPool(2);
        Callable<Produit> entree=()->{depart.await();return service.enregistrerEntreeStock(p.id(),5);};
        try {
            var a=pool.submit(entree);var b=pool.submit(entree);depart.countDown();
            a.get(15,TimeUnit.SECONDS);b.get(15,TimeUnit.SECONDS);
            assertEquals(10,service.obtenirProduitParId(p.id()).getQuantite());
            assertEquals(2,service.obtenirMouvements(p.id()).size());
        } finally {pool.shutdownNow();}
    }
}
