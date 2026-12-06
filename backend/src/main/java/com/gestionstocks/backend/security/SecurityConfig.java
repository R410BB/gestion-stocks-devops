package com.gestionstocks.backend.security;
import com.gestionstocks.backend.repository.UtilisateurRepository;
import org.springframework.context.annotation.*;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.core.userdetails.*;
import org.springframework.security.crypto.password.*;
import org.springframework.security.crypto.bcrypt.BCryptPasswordEncoder;
import org.springframework.http.HttpMethod;
import org.springframework.security.web.authentication.AnonymousAuthenticationFilter;

@Configuration @EnableMethodSecurity
public class SecurityConfig {
    @Bean PasswordEncoder passwordEncoder(){return new BCryptPasswordEncoder(12);}
    @Bean UserDetailsService users(UtilisateurRepository utilisateurs){
        return username->utilisateurs.findByUsername(username).map(u->User.withUsername(u.getUsername())
            .password(u.getPasswordHash()).roles(u.getRole().name()).disabled(!u.isActif()).build())
            .orElseThrow(()->new UsernameNotFoundException("Identifiants invalides"));
    }
    @Bean SecurityFilterChain security(HttpSecurity http,UtilisateurRepository utilisateurs,
        @org.springframework.beans.factory.annotation.Value("${server.servlet.session.cookie.name:JSESSIONID}") String sessionCookieName) throws Exception {
        http.authorizeHttpRequests(a->a
            .requestMatchers("/api/auth/csrf","/api/auth/login","/actuator/health","/error").permitAll()
            .requestMatchers("/api/admin/**").hasRole("ADMIN")
            .requestMatchers(HttpMethod.GET,"/api/**","/swagger-ui/**").authenticated()
            .requestMatchers("/api/**").hasAnyRole("ADMIN","GESTIONNAIRE")
            .anyRequest().denyAll())
            .formLogin(f->f.loginProcessingUrl("/api/auth/login")
                .successHandler((r,s,a)->{r.getSession().setAttribute("accountStamp",utilisateurs.findByUsername(a.getName()).orElseThrow().getPasswordHash());s.setContentType("application/json;charset=UTF-8");s.getWriter().write("{\"message\":\"Connexion réussie\"}");})
                .failureHandler((r,s,e)->{s.setStatus(401);s.setContentType("application/json;charset=UTF-8");s.getWriter().write("{\"message\":\"Identifiants invalides\"}");}))
            .logout(l->l.logoutUrl("/api/auth/logout").invalidateHttpSession(true).deleteCookies(sessionCookieName)
                .logoutSuccessHandler((r,s,a)->s.setStatus(204)))
            .exceptionHandling(e->e
                .authenticationEntryPoint((r,s,x)->{s.setStatus(401);s.setContentType("application/json;charset=UTF-8");s.getWriter().write("{\"message\":\"Connexion requise\"}");})
                .accessDeniedHandler((r,s,x)->{s.setStatus(403);s.setContentType("application/json;charset=UTF-8");s.getWriter().write("{\"message\":\"Accès refusé ou session expirée. Actualisez la page.\"}");}))
            .addFilterAfter(new SessionAccountFilter(utilisateurs),AnonymousAuthenticationFilter.class);
        // CSRF de session conservé, y compris pour la connexion. Aucune origine tierce autorisée.
        return http.build();
    }
}
