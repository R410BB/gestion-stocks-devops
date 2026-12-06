package com.gestionstocks.backend.security;
import com.gestionstocks.backend.repository.UtilisateurRepository;
import jakarta.servlet.*;
import jakarta.servlet.http.*;
import java.io.IOException;
import java.util.List;
import org.springframework.web.filter.OncePerRequestFilter;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.authority.SimpleGrantedAuthority;

public class SessionAccountFilter extends OncePerRequestFilter {
    private final UtilisateurRepository users;
    public SessionAccountFilter(UtilisateurRepository users){this.users=users;}
    @Override protected void doFilterInternal(HttpServletRequest r,HttpServletResponse s,FilterChain chain) throws ServletException,IOException {
        var auth=SecurityContextHolder.getContext().getAuthentication();
        if(auth!=null&&auth.isAuthenticated()&&!"anonymousUser".equals(auth.getName())) {
            var user=users.findByUsername(auth.getName()).orElse(null);
            Object stamp=r.getSession(false)==null?null:r.getSession(false).getAttribute("accountStamp");
            boolean passwordChanged=stamp!=null && user!=null && !stamp.equals(user.getPasswordHash());
            if(user==null||!user.isActif()||passwordChanged){
                if(r.getSession(false)!=null)r.getSession(false).invalidate();
                SecurityContextHolder.clearContext();
                s.setStatus(401);s.setContentType("application/json;charset=UTF-8");s.getWriter().write("{\"message\":\"Session révoquée. Reconnectez-vous.\"}");return;
            }
            SecurityContextHolder.getContext().setAuthentication(new UsernamePasswordAuthenticationToken(
                auth.getPrincipal(),null,List.of(new SimpleGrantedAuthority("ROLE_"+user.getRole().name()))));
        }
        chain.doFilter(r,s);
    }
}
