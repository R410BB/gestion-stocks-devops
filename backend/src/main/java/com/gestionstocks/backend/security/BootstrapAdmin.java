package com.gestionstocks.backend.security;
import com.gestionstocks.backend.entity.Utilisateur;
import com.gestionstocks.backend.repository.UtilisateurRepository;
import org.springframework.stereotype.Component;
import org.springframework.boot.ApplicationRunner;
import org.springframework.boot.ApplicationArguments;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.transaction.annotation.Transactional;

@Component
public class BootstrapAdmin implements ApplicationRunner {
    private final UtilisateurRepository users; private final PasswordEncoder encoder;
    @Value("${app.bootstrap.username:}") private String username;
    @Value("${app.bootstrap.password:}") private String password;
    public BootstrapAdmin(UtilisateurRepository users,PasswordEncoder encoder){this.users=users;this.encoder=encoder;}
    @Override @Transactional public void run(ApplicationArguments args) {
        if(users.count()!=0 || username.isBlank() && password.isBlank())return;
        if(!username.matches("[A-Za-z0-9._-]{3,100}")||password.length()<12||password.getBytes(java.nio.charset.StandardCharsets.UTF_8).length>72)
            throw new IllegalStateException("Configurer un compte initial valide et un mot de passe de 12 caractères minimum (72 octets maximum)");
        users.save(new Utilisateur(username,encoder.encode(password),Utilisateur.Role.ADMIN));
    }
}
