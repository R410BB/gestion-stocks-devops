package com.gestionstocks.backend.controller;
import com.gestionstocks.backend.entity.Utilisateur;
import com.gestionstocks.backend.repository.UtilisateurRepository;
import com.gestionstocks.backend.exception.MetierException;
import jakarta.validation.Valid;
import jakarta.validation.constraints.*;
import org.springframework.web.bind.annotation.*;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.security.core.Authentication;
import org.springframework.transaction.annotation.Transactional;
import java.util.*;

@RestController @RequestMapping("/api/admin/utilisateurs")
@Transactional
public class AdminController {
    private final UtilisateurRepository users; private final PasswordEncoder encoder; private final org.springframework.jdbc.core.JdbcTemplate jdbc;
    public AdminController(UtilisateurRepository users,PasswordEncoder encoder,org.springframework.jdbc.core.JdbcTemplate jdbc){this.users=users;this.encoder=encoder;this.jdbc=jdbc;}
    public record Compte(Long id,String username,Utilisateur.Role role,boolean actif){
        static Compte of(Utilisateur u){return new Compte(u.getId(),u.getUsername(),u.getRole(),u.isActif());}
    }
    public record Creation(@NotBlank @Pattern(regexp="[A-Za-z0-9._-]{3,100}") String username,
        @NotBlank @Size(min=12,max=72) String password,@NotNull Utilisateur.Role role){}
    public record Modification(@NotNull Utilisateur.Role role,@NotNull Boolean actif,@Size(max=72) String password){}
    @GetMapping public List<Compte> liste(){return users.findAll(org.springframework.data.domain.Sort.by("username")).stream().map(Compte::of).toList();}
    @PostMapping @ResponseStatus(org.springframework.http.HttpStatus.CREATED)
    public Compte creer(@Valid @RequestBody Creation r){
        if(users.existsByUsername(r.username()))throw MetierException.conflit("Cet identifiant existe déjà");
        verifierMotDePasse(r.password());
        return Compte.of(users.save(new Utilisateur(r.username(),encoder.encode(r.password()),r.role())));
    }
    @PutMapping("/{id}") public Compte modifier(@PathVariable Long id,@Valid @RequestBody Modification r,Authentication a){
        jdbc.execute("SELECT pg_advisory_xact_lock(842019)");
        var acteur=users.findByUsername(a.getName()).orElseThrow(()->MetierException.absent("Utilisateur introuvable"));
        if(!acteur.isActif()||acteur.getRole()!=Utilisateur.Role.ADMIN)
            throw new MetierException(org.springframework.http.HttpStatus.FORBIDDEN,"Droits administrateur révoqués");
        var u=users.findById(id).orElseThrow(()->MetierException.absent("Utilisateur introuvable"));
        if(u.getUsername().equals(a.getName())&&(!r.actif()||r.role()!=Utilisateur.Role.ADMIN))
            throw MetierException.conflit("Vous ne pouvez pas désactiver ou rétrograder votre propre compte");
        if(u.getRole()==Utilisateur.Role.ADMIN && u.isActif() && (!r.actif()||r.role()!=Utilisateur.Role.ADMIN)
            && users.findAll().stream().filter(x->x.getRole()==Utilisateur.Role.ADMIN&&x.isActif()).count()<=1)
            throw MetierException.conflit("Conserver au moins un administrateur actif");
        u.setRole(r.role());u.setActif(r.actif());
        if(r.password()!=null&&!r.password().isBlank()){
            verifierMotDePasse(r.password());u.setPasswordHash(encoder.encode(r.password()));
        }
        return Compte.of(u);
    }
    private void verifierMotDePasse(String p){
        if(p.length()<12||p.getBytes(java.nio.charset.StandardCharsets.UTF_8).length>72)
            throw MetierException.invalide("Mot de passe : 12 caractères minimum, 72 octets maximum");
    }
}
