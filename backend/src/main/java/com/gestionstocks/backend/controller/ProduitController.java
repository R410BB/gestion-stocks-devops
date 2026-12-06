package com.gestionstocks.backend.controller;
import com.gestionstocks.backend.entity.*;
import com.gestionstocks.backend.dto.*;
import com.gestionstocks.backend.service.*;
import jakarta.validation.Valid;
import jakarta.validation.constraints.*;
import org.springframework.http.*;
import org.springframework.web.bind.annotation.*;
import java.util.List;

@RestController @RequestMapping("/api/produits")
public class ProduitController {
    private final ProduitService service; private final ConsultationService consultation;
    public ProduitController(ProduitService service,ConsultationService consultation){this.service=service;this.consultation=consultation;}
    @PostMapping @ResponseStatus(HttpStatus.CREATED)
    public ProduitDto ajouterProduit(@Valid @RequestBody ProduitRequete r){return service.creer(r);}
    @org.springframework.transaction.annotation.Transactional(readOnly=true)
    @GetMapping public List<ProduitDto> liste(){return service.obtenirTousLesProduits().stream().map(ProduitDto::of).toList();}
    @GetMapping("/page") public ConsultationService.PageDto<ProduitDto> page(
        @RequestParam(defaultValue="") String q,@RequestParam(required=false) Long categorie,
        @RequestParam(defaultValue="") String statut,@RequestParam(defaultValue="false") boolean archives,
        @RequestParam(defaultValue="0") int page,@RequestParam(defaultValue="15") int size,
        @RequestParam(defaultValue="nom") String sort,@RequestParam(defaultValue="asc") String direction){
        return consultation.produits(q,categorie,statut,archives,page,size,sort,direction);
    }
    @GetMapping("/export") public ResponseEntity<String> export(
        @RequestParam(defaultValue="") String q,@RequestParam(required=false) Long categorie,
        @RequestParam(defaultValue="") String statut,@RequestParam(defaultValue="false") boolean archives){
        return csv(consultation.exportProduits(q,categorie,statut,archives),"produits.csv");
    }
    @org.springframework.transaction.annotation.Transactional(readOnly=true)
    @GetMapping("/{id}") public ProduitDto obtenir(@PathVariable Long id){return ProduitDto.of(service.obtenirProduitParId(id));}
    @PutMapping("/{id}") public ProduitDto modifier(@PathVariable Long id,@Valid @RequestBody ProduitRequete r){return service.modifier(id,r);}
    @DeleteMapping("/{id}") @ResponseStatus(HttpStatus.NO_CONTENT)
    public void supprimer(@PathVariable Long id){service.supprimerProduit(id);}
    @GetMapping("/{id}/mouvements") public List<MouvementStockDto> historique(@PathVariable Long id){return service.obtenirMouvements(id);}
    public record MouvementRequete(@NotNull @Positive Integer quantite,@Size(max=500) String motif){}
    @PatchMapping("/{id}/entree-stock") public ProduitDto entree(@PathVariable Long id,@Valid @RequestBody MouvementRequete r){
        return service.mouvementDto(id,r.quantite(),true,r.motif());
    }
    @PatchMapping("/{id}/sortie-stock") public ProduitDto sortie(@PathVariable Long id,@Valid @RequestBody MouvementRequete r){
        return service.mouvementDto(id,r.quantite(),false,r.motif());
    }
    public static ResponseEntity<String> csv(String body,String filename){
        return ResponseEntity.ok().contentType(MediaType.parseMediaType("text/csv;charset=UTF-8"))
            .header(HttpHeaders.CONTENT_DISPOSITION,"attachment; filename=\""+filename+"\"").body(body);
    }
}
