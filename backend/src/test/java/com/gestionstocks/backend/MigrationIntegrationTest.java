package com.gestionstocks.backend;
import org.junit.jupiter.api.Test;
import org.testcontainers.postgresql.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.*;
import org.flywaydb.core.Flyway;
import java.sql.*;
import java.nio.charset.StandardCharsets;
import static org.junit.jupiter.api.Assertions.*;

@Testcontainers
class MigrationIntegrationTest {
    @Container static final PostgreSQLContainer postgres=new PostgreSQLContainer("postgres:17-alpine");
    @Test void adoptionPreserveAnciennesDonneesSansInventerDeSoldes() throws Exception {
        try(var c=DriverManager.getConnection(postgres.getJdbcUrl(),postgres.getUsername(),postgres.getPassword());var s=c.createStatement()) {
            String ancien=new String(getClass().getResourceAsStream("/db/migration/V1__schema_historique.sql").readAllBytes(),StandardCharsets.UTF_8);
            s.execute(ancien);
            s.execute("ALTER TABLE mouvements_stock ADD CONSTRAINT mouvements_stock_type_check CHECK (type IN ('ENTREE','SORTIE'))");
            s.execute("INSERT INTO produits(nom,reference,prix,quantite,seuil_alerte) VALUES('Ancien','OLD-1',12.50,9,2)");
            s.execute("INSERT INTO mouvements_stock(produit_id,type,quantite,date_heure) VALUES(1,'ENTREE',3,'2026-11-16 12:00:00')");
        }
        Flyway.configure().dataSource(postgres.getJdbcUrl(),postgres.getUsername(),postgres.getPassword())
            .baselineOnMigrate(true).baselineVersion("1").load().migrate();
        try(var c=DriverManager.getConnection(postgres.getJdbcUrl(),postgres.getUsername(),postgres.getPassword());var s=c.createStatement()){
            try(var r=s.executeQuery("SELECT quantite,prix,archive FROM produits WHERE reference='OLD-1'")){
                assertTrue(r.next());assertEquals(9,r.getInt(1));assertEquals("12.50",r.getBigDecimal(2).toString());assertFalse(r.getBoolean(3));
            }
            try(var r=s.executeQuery("SELECT COUNT(*),COUNT(quantite_avant),COUNT(quantite_apres) FROM mouvements_stock")){
                assertTrue(r.next());assertEquals(1,r.getLong(1));assertEquals(0,r.getLong(2));assertEquals(0,r.getLong(3));
            }
            s.execute("INSERT INTO mouvements_stock(produit_id,type,quantite,date_heure) VALUES(1,'AJUSTEMENT',1,CURRENT_TIMESTAMP)");
        }
    }
}
