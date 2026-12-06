package com.gestionstocks.backend.service;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;
class CsvTest {
    @Test void neutraliseFormulesEtEchappeGuillemets(){
        assertEquals("\"'=1+1\"",ConsultationService.cellule("=1+1"));
        assertEquals("\"'  @SUM(1)\"",ConsultationService.cellule("  @SUM(1)"));
        assertEquals("\"a\"\"b\"",ConsultationService.cellule("a\"b"));
        assertEquals("\"'=1\\n+2\"".replace("\\n","\n"),ConsultationService.cellule("=1\n+2"));
    }
}
