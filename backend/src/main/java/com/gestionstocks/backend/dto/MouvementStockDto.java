package com.gestionstocks.backend.dto;

import com.gestionstocks.backend.entity.TypeMouvement;
import java.time.LocalDateTime;

public record MouvementStockDto(Long id, Long produitId, TypeMouvement type,
                                Integer quantite, LocalDateTime dateHeure) {
}
