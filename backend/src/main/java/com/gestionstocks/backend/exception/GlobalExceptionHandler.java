package com.gestionstocks.backend.exception;
import org.springframework.http.*;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.bind.MethodArgumentNotValidException;
import org.springframework.dao.*;
import org.springframework.http.converter.HttpMessageNotReadableException;
import org.springframework.web.method.annotation.MethodArgumentTypeMismatchException;
import java.util.*;

@RestControllerAdvice
public class GlobalExceptionHandler {
    @ExceptionHandler(MetierException.class)
    public ResponseEntity<Map<String,Object>> metier(MetierException e) { return reponse(e.getStatut(),e.getMessage()); }
    @ExceptionHandler(MethodArgumentNotValidException.class)
    public ResponseEntity<Map<String,Object>> validation(MethodArgumentNotValidException e) {
        Map<String,String> champs=new LinkedHashMap<>();
        e.getBindingResult().getFieldErrors().forEach(f->champs.putIfAbsent(f.getField(),f.getDefaultMessage()));
        return ResponseEntity.badRequest().body(Map.of("message","Vérifiez les champs du formulaire","champs",champs));
    }
    @ExceptionHandler({HttpMessageNotReadableException.class,MethodArgumentTypeMismatchException.class,IllegalArgumentException.class})
    public ResponseEntity<Map<String,Object>> invalide(Exception e) { return reponse(HttpStatus.BAD_REQUEST,"Données invalides"); }
    @ExceptionHandler(ArithmeticException.class)
    public ResponseEntity<Map<String,Object>> limite(Exception e) { return reponse(HttpStatus.BAD_REQUEST,"La quantité dépasse la capacité autorisée"); }
    @ExceptionHandler({DataIntegrityViolationException.class,OptimisticLockingFailureException.class})
    public ResponseEntity<Map<String,Object>> conflit(Exception e) { return reponse(HttpStatus.CONFLICT,"Conflit de données : référence déjà utilisée ou données modifiées"); }
    @ExceptionHandler(PessimisticLockingFailureException.class)
    public ResponseEntity<Map<String,Object>> verrou(Exception e) { return reponse(HttpStatus.CONFLICT,"Produit occupé. Actualisez puis réessayez."); }
    private ResponseEntity<Map<String,Object>> reponse(HttpStatus statut,String message) {
        return ResponseEntity.status(statut).body(Map.of("message",message,"statut",statut.value()));
    }
}
