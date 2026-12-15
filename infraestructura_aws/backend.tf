# Estado remoto de Terraform en S3 (a4 del checklist). Migrado el 14/12/2026 con terraform init -migrate-state:
# el tfstate ya no vive en un PC. El bucket miayudante-tfstate-<cuenta> es privado, con versionamiento, y
# use_lockfile evita que dos personas apliquen a la vez (requiere Terraform 1.10 o superior).
#
# Para usarlo: terraform init (con las credenciales del Learner Lab) y luego plan/apply como siempre.
# Los valores que no son secretos van en terraform.tfvars (ver terraform.tfvars.ejemplo); db_password se
# pasa con -var y nunca se escribe en un archivo.
# El CI no se ve afectado: valida con terraform init -backend=false.
terraform {
  backend "s3" {
    bucket       = "miayudante-tfstate-654654434782"
    key          = "produccion/terraform.tfstate"
    region       = "us-east-1"
    encrypt      = true
    use_lockfile = true
  }
}
