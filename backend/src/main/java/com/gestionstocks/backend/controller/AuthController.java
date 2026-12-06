package com.gestionstocks.backend.controller;
import org.springframework.web.bind.annotation.*;
import org.springframework.security.web.csrf.CsrfToken;
import org.springframework.security.core.Authentication;
import java.util.Map;
@RestController @RequestMapping("/api/auth")
public class AuthController {
    @GetMapping("/csrf") public Map<String,String> csrf(CsrfToken token){
        return Map.of("token",token.getToken(),"headerName",token.getHeaderName());
    }
    @GetMapping("/me") public Map<String,String> me(Authentication a){
        return Map.of("username",a.getName(),"role",a.getAuthorities().iterator().next().getAuthority().replace("ROLE_",""));
    }
}
