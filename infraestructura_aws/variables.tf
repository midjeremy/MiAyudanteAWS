variable "aws_region" {
  default = "us-east-1"
}

variable "key_name" {
  description = "Par de claves SSH de la instancia EC2 (vockey en AWS Learner Lab)"
  type        = string
  default     = "vockey"
}

variable "db_password" {
  description = "Contraseña para RDS PostgreSQL"
  type        = string
  sensitive   = true

  validation {
    condition     = length(var.db_password) >= 8
    error_message = "db_password debe tener al menos 8 caracteres."
  }
}

variable "correo_alertas" {
  description = "Correo del Líder Cloud para las alarmas de CloudWatch (vacío = sin correo)"
  type        = string
  default     = ""
}

variable "ssh_cidrs" {
  description = <<-EOT
    Redes que pueden entrar por SSH (puerto 22). Por defecto abierto, porque el deploy corre en runners de
    GitHub Actions con IP variable; el acceso sigue exigiendo la llave privada. Para cerrarlo, poner aquí la IP
    fija del equipo (ej. ["200.1.2.3/32"]) y desplegar con un runner propio o abriendo el puerto solo durante el deploy.
  EOT
  type        = list(string)
  default     = ["0.0.0.0/0"]
}

variable "proteger_base" {
  description = "Protección contra borrado de RDS. Ponerla en false solo para un terraform destroy planificado."
  type        = bool
  default     = true
}

variable "activar_cloudtrail" {
  description = "Crea un registro de auditoría de CloudTrail en un bucket propio. El Learner Lab puede no permitirlo."
  type        = bool
  default     = false
}

variable "presupuesto_mensual_usd" {
  description = "Presupuesto mensual en USD con aviso al 80 % y al 100 % (0 = sin presupuesto). Requiere correo_alertas."
  type        = number
  default     = 0
}
