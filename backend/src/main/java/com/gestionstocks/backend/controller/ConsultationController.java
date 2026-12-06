package com.gestionstocks.backend.controller;
import com.gestionstocks.backend.service.ConsultationService;
import com.gestionstocks.backend.dto.MouvementStockDto;
import com.gestionstocks.backend.entity.TypeMouvement;
import org.springframework.web.bind.annotation.*;
import org.springframework.http.ResponseEntity;
import java.time.LocalDate;
import java.util.Map;
@RestController @RequestMapping("/api")
public class ConsultationController {
    private final ConsultationService service;
    public ConsultationController(ConsultationService s){service=s;}
    @GetMapping("/dashboard") public Map<String,Object> dashboard(){return service.dashboard();}
    @GetMapping("/mouvements") public ConsultationService.PageDto<MouvementStockDto> mouvements(
        @RequestParam(required=false) Long produit,@RequestParam(required=false) TypeMouvement type,
        @RequestParam(required=false) LocalDate debut,@RequestParam(required=false) LocalDate fin,
        @RequestParam(defaultValue="0") int page,@RequestParam(defaultValue="15") int size){
        return service.mouvements(produit,type,debut,fin,page,size);
    }
    @GetMapping("/mouvements/export") public ResponseEntity<String> export(
        @RequestParam(required=false) Long produit,@RequestParam(required=false) TypeMouvement type,
        @RequestParam(required=false) LocalDate debut,@RequestParam(required=false) LocalDate fin){
        return ProduitController.csv(service.exportMouvements(produit,type,debut,fin),"mouvements.csv");
    }
}
