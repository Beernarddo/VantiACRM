package tech.vantia.crm.auth;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpStatus;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.crypto.bcrypt.BCryptPasswordEncoder;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.web.authentication.UsernamePasswordAuthenticationFilter;
import org.springframework.security.web.header.writers.ReferrerPolicyHeaderWriter;
import tech.vantia.crm.empresa.EmpresaRepository;
import tech.vantia.crm.usuario.UsuarioRepository;

@Configuration
@EnableMethodSecurity
public class SecurityConfig {

    @Bean
    PasswordEncoder passwordEncoder() {
        return new BCryptPasswordEncoder();
    }

    @Bean
    SecurityFilterChain filtros(HttpSecurity http, JwtService jwt, UsuarioRepository usuarios,
                                EmpresaRepository empresas, tech.vantia.crm.integracao.ChaveApiRepository chaves,
                                tech.vantia.crm.integracao.ChaveApiService chaveService,
                                tech.vantia.crm.console.OperadorService operadores, RegistroDeUso uso) throws Exception {
        http
            // API sem cookie de sessão (token no cabeçalho Authorization), então CSRF não se aplica.
            .csrf(c -> c.disable())
            .sessionManagement(s -> s.sessionCreationPolicy(SessionCreationPolicy.STATELESS))
            .headers(h -> h
                .frameOptions(f -> f.deny())
                .referrerPolicy(r -> r.policy(ReferrerPolicyHeaderWriter.ReferrerPolicy.SAME_ORIGIN)))
            .authorizeHttpRequests(a -> a
                .requestMatchers("/api/publico/**", "/actuator/health").permitAll()
                .requestMatchers("/api/integracao/**").hasRole("INTEGRACAO")
                .requestMatchers("/api/console/publico/**").permitAll()
                .requestMatchers("/api/console/**").hasRole("CONSOLE")
                .requestMatchers("/api/**").authenticated()
                // Tela (HTML, CSS, JS, imagens) é pública; os dados só saem pela API.
                .anyRequest().permitAll())
            .exceptionHandling(e -> e.authenticationEntryPoint((req, res, ex) -> {
                res.setStatus(HttpStatus.UNAUTHORIZED.value());
                res.setContentType("application/json;charset=UTF-8");
                res.getWriter().write("{\"erro\":\"Entre na sua conta para continuar.\"}");
            }))
            .addFilterBefore(new JwtFilter(jwt, usuarios, empresas, chaves, chaveService, operadores, uso), UsernamePasswordAuthenticationFilter.class);
        return http.build();
    }
}
