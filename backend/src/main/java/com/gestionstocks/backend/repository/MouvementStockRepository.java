package com.gestionstocks.backend.repository;

import com.gestionstocks.backend.entity.MouvementStock;
import org.springframework.data.jpa.repository.JpaRepository;
import java.util.List;

public interface MouvementStockRepository extends JpaRepository<MouvementStock, Long>, org.springframework.data.jpa.repository.JpaSpecificationExecutor<MouvementStock> {
    List<MouvementStock> findByProduitIdOrderByDateHeureDescIdDesc(Long produitId);
}
