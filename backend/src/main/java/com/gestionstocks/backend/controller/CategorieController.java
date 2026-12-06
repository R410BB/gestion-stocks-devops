package com.gestionstocks.backend.controller;
import com.gestionstocks.backend.entity.Categorie;
import com.gestionstocks.backend.repository.CategorieRepository;
import com.gestionstocks.backend.exception.MetierException;
import org.springframework.web.bind.annotation.*;
import org.springframework.transaction.annotation.Transactional;
import jakarta.validation.Valid;
import jakarta.validation.constraints.*;
import java.util.List;
@RestController @RequestMapping("/api/categories") @Transactional
public class CategorieController {
    private final CategorieRepository categories;
    public CategorieController(CategorieRepository c){categories=c;}
    public record Requete(@NotBlank @Size(max=100) String nom){}
    @GetMapping public List<Categorie> liste(){return categories.findAll(org.springframework.data.domain.Sort.by("nom"));}
    @PostMapping @ResponseStatus(org.springframework.http.HttpStatus.CREATED)
    public Categorie creer(@Valid @RequestBody Requete r){
        String nom=r.nom().trim();
        if(categories.existsByNomIgnoreCase(nom))throw MetierException.conflit("Cette catégorie existe déjà");
        return categories.save(new Categorie(nom));
    }
    @PutMapping("/{id}") public Categorie modifier(@PathVariable Long id,@Valid @RequestBody Requete r){
        var c=categories.findById(id).orElseThrow(()->MetierException.absent("Catégorie introuvable"));
        if(!c.getNom().equalsIgnoreCase(r.nom().trim())&&categories.existsByNomIgnoreCase(r.nom().trim()))
            throw MetierException.conflit("Cette catégorie existe déjà");
        c.setNom(r.nom().trim());return c;
    }
    @DeleteMapping("/{id}") @ResponseStatus(org.springframework.http.HttpStatus.NO_CONTENT)
    public void supprimer(@PathVariable Long id){
        var c=categories.findById(id).orElseThrow(()->MetierException.absent("Catégorie introuvable"));
        categories.delete(c);categories.flush();
    }
}
