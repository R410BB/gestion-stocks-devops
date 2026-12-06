package com.gestionstocks.backend.entity;
import jakarta.persistence.*;
@Entity @Table(name="utilisateurs")
public class Utilisateur {
    public enum Role { ADMIN, GESTIONNAIRE, LECTEUR }
    @Id @GeneratedValue(strategy=GenerationType.IDENTITY) private Long id;
    @Column(nullable=false,unique=true,length=100) private String username;
    @Column(nullable=false) private String passwordHash;
    @Enumerated(EnumType.STRING) @Column(nullable=false,length=30) private Role role;
    @Column(nullable=false) private boolean actif=true;
    protected Utilisateur() {}
    public Utilisateur(String username,String hash,Role role) { this.username=username; passwordHash=hash; this.role=role; }
    public Long getId(){return id;} public String getUsername(){return username;}
    public String getPasswordHash(){return passwordHash;} public Role getRole(){return role;} public boolean isActif(){return actif;}
    public void setPasswordHash(String hash){passwordHash=hash;} public void setRole(Role role){this.role=role;}
    public void setActif(boolean actif){this.actif=actif;}
}
