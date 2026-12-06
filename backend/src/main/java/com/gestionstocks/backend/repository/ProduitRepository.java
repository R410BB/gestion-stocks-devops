
package com.gestionstocks.backend.repository;

import com.gestionstocks.backend.entity.Produit;
import org.springframework.data.jpa.repository.JpaRepository;

import java.util.Optional;

public interface ProduitRepository extends JpaRepository<Produit, Long>, org.springframework.data.jpa.repository.JpaSpecificationExecutor<Produit> {
    @org.springframework.data.jpa.repository.Lock(jakarta.persistence.LockModeType.PESSIMISTIC_WRITE)
    @org.springframework.data.jpa.repository.Query("select p from Produit p where p.id = :id")
    Optional<Produit> findByIdForUpdate(@org.springframework.data.repository.query.Param("id") Long id);

    Optional<Produit> findByReference(String reference);

    boolean existsByReference(String reference);
}
