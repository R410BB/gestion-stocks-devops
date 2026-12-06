package com.gestionstocks.backend.repository;
import com.gestionstocks.backend.entity.Categorie;
import org.springframework.data.jpa.repository.JpaRepository;
public interface CategorieRepository extends JpaRepository<Categorie, Long> {
    boolean existsByNomIgnoreCase(String nom);
}
