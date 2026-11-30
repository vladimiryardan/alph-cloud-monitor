terraform {
  backend "s3" {
    bucket       = "alph-cloud-monitor-tfstate-789655958476"
    key          = "dev/terraform.tfstate"
    region       = "ap-northeast-1"
    encrypt      = true
    use_lockfile = true
  }
}
