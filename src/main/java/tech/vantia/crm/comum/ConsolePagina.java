package tech.vantia.crm.comum;

import org.springframework.stereotype.Controller;
import org.springframework.web.bind.annotation.GetMapping;

/** O Console Vantia é outra página (outro app), servida em /console. */
@Controller
public class ConsolePagina {

    @GetMapping({"/console", "/console/"})
    public String console() {
        return "forward:/console/index.html";
    }
}
