package com.gestionstocks.backend;
import com.gestionstocks.backend.entity.Utilisateur;
import com.gestionstocks.backend.repository.UtilisateurRepository;
import org.junit.jupiter.api.*;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.web.context.WebApplicationContext;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.test.web.servlet.*;
import org.springframework.test.web.servlet.setup.MockMvcBuilders;
import org.testcontainers.postgresql.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.*;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.*;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;
import static org.springframework.security.test.web.servlet.setup.SecurityMockMvcConfigurers.springSecurity;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.*;
import static org.junit.jupiter.api.Assertions.*;
import org.springframework.mock.web.MockHttpSession;

@org.springframework.test.annotation.DirtiesContext(classMode=org.springframework.test.annotation.DirtiesContext.ClassMode.AFTER_CLASS)
@SpringBootTest(properties="server.servlet.session.cookie.name=STOCKPILOT_TEST_SESSION") @ActiveProfiles("test") @Testcontainers
class SecurityIntegrationTest {
    @Container static final PostgreSQLContainer postgres=new PostgreSQLContainer("postgres:17-alpine");
    @DynamicPropertySource static void db(DynamicPropertyRegistry r){
        r.add("spring.datasource.url",postgres::getJdbcUrl);r.add("spring.datasource.username",postgres::getUsername);r.add("spring.datasource.password",postgres::getPassword);
    }
    @Autowired WebApplicationContext context;
    @Autowired UtilisateurRepository users;
    @Autowired PasswordEncoder encoder;
    MockMvc mvc;
    @BeforeEach void setup(){
        mvc=MockMvcBuilders.webAppContextSetup(context).apply(springSecurity()).build();
        for(var role:Utilisateur.Role.values())if(!users.existsByUsername(role.name()))
            users.save(new Utilisateur(role.name(),encoder.encode("test-password-unique"),role));
    }
    @Test void anonymeRefuseEtCsrfDisponible() throws Exception {
        mvc.perform(get("/api/produits/page")).andExpect(status().isUnauthorized());
        mvc.perform(get("/api/auth/csrf")).andExpect(status().isOk()).andExpect(jsonPath("$.token").exists());
    }
    @Test void lecteurConsulteSansEcrire() throws Exception {
        mvc.perform(get("/api/produits/page").with(user("LECTEUR").roles("LECTEUR"))).andExpect(status().isOk());
        mvc.perform(post("/api/categories").with(user("LECTEUR").roles("LECTEUR")).with(csrf()).contentType("application/json").content("{\"nom\":\"Interdit\"}")).andExpect(status().isForbidden());
    }
    @Test void gestionnaireSansAdministrationEtCsrfObligatoire() throws Exception {
        mvc.perform(get("/api/admin/utilisateurs").with(user("GESTIONNAIRE").roles("GESTIONNAIRE"))).andExpect(status().isForbidden());
        mvc.perform(post("/api/categories").with(user("GESTIONNAIRE").roles("GESTIONNAIRE")).contentType("application/json").content("{\"nom\":\"Sans jeton\"}")).andExpect(status().isForbidden());
        mvc.perform(post("/api/categories").with(user("GESTIONNAIRE").roles("GESTIONNAIRE")).with(csrf()).contentType("application/json").content("{\"nom\":\"Cat-"+System.nanoTime()+"\"}")).andExpect(status().isCreated());
    }
    @Test void adminNePeutPasSeRetrograder() throws Exception {
        Long id=users.findByUsername("ADMIN").orElseThrow().getId();
        mvc.perform(put("/api/admin/utilisateurs/"+id).with(user("ADMIN").roles("ADMIN")).with(csrf())
            .contentType("application/json").content("{\"role\":\"LECTEUR\",\"actif\":true}")).andExpect(status().isConflict());
    }
    @Test void connexionReelleEtDeconnexion() throws Exception {
        mvc.perform(post("/api/auth/login").with(csrf()).param("username","LECTEUR").param("password","incorrect"))
            .andExpect(status().isUnauthorized());
        var resultat=mvc.perform(post("/api/auth/login").with(csrf()).param("username","LECTEUR").param("password","test-password-unique"))
            .andExpect(status().isOk()).andReturn();
        assertEquals("UTF-8",resultat.getResponse().getCharacterEncoding());
        assertArrayEquals("{\"message\":\"Connexion réussie\"}".getBytes(java.nio.charset.StandardCharsets.UTF_8),resultat.getResponse().getContentAsByteArray());
        var session=(MockHttpSession)resultat.getRequest().getSession(false);assertNotNull(session);
        mvc.perform(get("/api/auth/me").session(session)).andExpect(status().isOk()).andExpect(jsonPath("$.role").value("LECTEUR"));
        mvc.perform(post("/api/auth/logout").session(session).with(csrf())).andExpect(status().isNoContent())
            .andExpect(cookie().maxAge("STOCKPILOT_TEST_SESSION",0));
    }
    @Test void motsDePasseEtHashNeSontPasExposes() throws Exception {
        mvc.perform(get("/api/admin/utilisateurs").with(user("ADMIN").roles("ADMIN")))
            .andExpect(status().isOk()).andExpect(jsonPath("$[0].passwordHash").doesNotExist());
        assertTrue(users.findByUsername("ADMIN").orElseThrow().getPasswordHash().startsWith("$2"));
    }

    @Test void swaggerEtValidationNumerique() throws Exception {
        mvc.perform(get("/api/openapi").with(user("ADMIN").roles("ADMIN")))
            .andExpect(status().isOk()).andExpect(jsonPath("$.openapi").exists());
        mvc.perform(post("/api/produits").with(user("GESTIONNAIRE").roles("GESTIONNAIRE")).with(csrf())
            .contentType("application/json").content("{\"nom\":\"Test\",\"reference\":\"DECIMAL\",\"prix\":1,\"quantite\":1.5,\"seuilAlerte\":0}"))
            .andExpect(status().isBadRequest());
    }
    @Test void changementMotDePasseInvalideLaSessionExistante() throws Exception {
        String nom="temp-"+System.nanoTime();
        var u=users.save(new Utilisateur(nom,encoder.encode("ancien-mot-de-passe"),Utilisateur.Role.LECTEUR));
        var login=mvc.perform(post("/api/auth/login").with(csrf()).param("username",nom).param("password","ancien-mot-de-passe"))
            .andExpect(status().isOk()).andReturn();
        var session=(MockHttpSession)login.getRequest().getSession(false);
        u.setPasswordHash(encoder.encode("nouveau-mot-de-passe"));users.saveAndFlush(u);
        mvc.perform(get("/api/auth/me").session(session)).andExpect(status().isUnauthorized());
    }
}
