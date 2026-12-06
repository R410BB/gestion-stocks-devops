package com.gestionstocks.backend.exception;
import org.springframework.http.HttpStatus;
public class MetierException extends IllegalArgumentException {
    private final HttpStatus statut;
    public MetierException(HttpStatus statut, String message) { super(message); this.statut = statut; }
    public HttpStatus getStatut() { return statut; }
    public static MetierException absent(String message) { return new MetierException(HttpStatus.NOT_FOUND, message); }
    public static MetierException conflit(String message) { return new MetierException(HttpStatus.CONFLICT, message); }
    public static MetierException invalide(String message) { return new MetierException(HttpStatus.BAD_REQUEST, message); }
}
