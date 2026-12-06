package com.gestionstocks.backend.repository;

import com.gestionstocks.backend.entity.MouvementStock;
import org.springframework.data.jpa.repository.JpaRepository;
import java.util.List;

public interface MouvementStockRepository extends JpaRepository<MouvementStock, Long> {
    List<MouvementStock> findByProduitIdOrderByDateHeureDescIdDesc(Long produitId);
}
